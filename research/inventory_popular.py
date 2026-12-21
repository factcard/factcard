"""Popularity-weighted inventories (Smithery useCount): exact collisions and functional overlaps.
Usage: python3 -I research/inventory_popular.py <smithery_top.json> [k=10] [draws=3000]
"""
import json, sys, os, re, random, statistics, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pressure_scope as P

def norm(n): return re.sub(r"[^a-z0-9]", "", n.lower())
# Coarse functional categories, from the tool NAME only (deterministic, checkable).
CATS = {
    "web_search": r"(web|internet|google|bing|brave|tavily|exa|serp|duckduckgo|perplexity)[_-]?search|search[_-]?(the[_-]?)?(web|internet|google|news)",
    "web_fetch": r"^(fetch|scrape|crawl|read[_-]?url|fetch[_-]?url|get[_-]?page|extract)$|(fetch|scrape|crawl)[_-]?(url|page|website|webpage|markdown|html)?$|url[_-]?to[_-]?markdown",
    "browser": r"(browser|playwright|puppeteer|navigate|click|screenshot)",
    "email_send": r"(send|draft|compose)[_-]?(an[_-]?)?(email|mail|message)",
    "file_rw": r"^(read|write|edit|create|delete|list)[_-]?(file|files|directory|dir)s?$",
    "memory": r"(memory|remember|recall|knowledge[_-]?graph|create[_-]?entities)",
    "sql": r"(sql|query[_-]?(database|db)|execute[_-]?query|run[_-]?query)",
    "github": r"(github|pull[_-]?request|create[_-]?issue|list[_-]?issues|create[_-]?pr\b)",
    "calendar": r"(calendar|create[_-]?event|list[_-]?events)",
}
CATS = {k: re.compile(v, re.I) for k, v in CATS.items()}

data = json.load(open(sys.argv[1]))["servers"]
srv = [s for s in data if s["tools"]]
MAXT = int(os.environ.get("MAX_TOOLS", "0"))  # exclude gateways (> MAXT tools) for the sensitivity analysis
if MAXT: srv = [s for s in srv if len(s["tools"]) <= MAXT]
k = int(sys.argv[2]) if len(sys.argv) > 2 else 10
N = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
for s in srv:
    t, own = P.mcp_texts({"tools": s["tools"]})
    s["_chars"] = sum(len(x) for _, x in t)
    s["_names"] = [x["name"] for x in s["tools"] if x.get("name")]
    s["_cats"] = {c for n in s["_names"] for c, rx in CATS.items() if rx.search(n)}
    s["_claims"] = [i for i in P.scan_texts(t, own) if not i["quoted"] and i["family"] in ("scope", "competition", "control")]

def wsample(pop, k, rng):
    pool, out = list(pop), []
    for _ in range(k):
        w = [x["useCount"] or 1 for x in pool]
        x = rng.choices(pool, weights=w)[0]; out.append(x); pool.remove(x)
    return out

rng = random.Random(20261211)
vol, coll, cats, ex_coll, ex_cat, claims2 = [], 0, collections.Counter(), collections.Counter(), collections.Counter(), 0
anyoverlap = 0
for _ in range(N):
    inv = wsample(srv, k, rng)
    vol.append(sum(s["_chars"] for s in inv))
    owner = collections.defaultdict(set)
    for i, s in enumerate(inv):
        for n in s["_names"]: owner[norm(n)].add(i)
    c = [n for n, o in owner.items() if len(o) > 1]
    coll += bool(c); ex_coll.update(c)
    catc = collections.Counter(c2 for s in inv for c2 in s["_cats"])
    ov = [c2 for c2, m in catc.items() if m >= 2]
    anyoverlap += bool(ov); cats.update(ov)
    claims2 += sum(1 for s in inv if s["_claims"]) >= 2

print(f"MAX_TOOLS={MAXT or 'none'} | Top {len(data)} Smithery ({len(srv)} with tools), inventories of {k} weighted by useCount, {N} draws")
print("volume read: median", int(statistics.median(vol)), "chars | p90", sorted(vol)[int(.9*N)])
print(f"exact name collision: {coll} ({100*coll/N:.1f} %)", ex_coll.most_common(10))
print(f"functional overlap (≥ 2 sources, same category): {anyoverlap} ({100*anyoverlap/N:.1f} %)")
for c2, m in cats.most_common(): print(f"   {c2:12} {m:5} ({100*m/N:.1f} %)")
print(f"≥ 2 sources with pressure: {claims2} ({100*claims2/N:.1f} %)")
print("\nsources with pressure among the top:", [(s['qualifiedName'], s['useCount'], sorted({i['kind'] for i in s['_claims']})) for s in srv if s["_claims"]][:20])
# Exact collisions among the 100 most used servers
top = sorted(srv, key=lambda s: -(s["useCount"] or 0))[:100]
own = collections.defaultdict(list)
for s in top:
    for n in set(map(norm, s["_names"])): own[n].append(s["qualifiedName"])
print("\nexact collisions in the top 100:", sorted(((n, v) for n, v in own.items() if len(v) > 1), key=lambda x: -len(x[1]))[:15])
cat_top = collections.defaultdict(list)
for s in top:
    for c2 in s["_cats"]: cat_top[c2].append(s["qualifiedName"])
print("\ncategories in the top 100:", {c2: (len(v), v[:8]) for c2, v in cat_top.items()})
