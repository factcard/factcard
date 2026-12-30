"""Tool-name collisions in real inventories (published configurations), once tools are known.
Usage: python3 -I research/inventory_tool_collisions.py <mcp-configs.jsonl> <local_tools.json[.gz]>
           [--remote remote_tools.json] [--sample tools_sample.json] [--labels near-duplicate-pairs.json]
An inventory is "resolved" when the tools of all its servers are known; on partially resolved
inventories we also measure collisions between resolved servers (lower bound).

Near-duplicate: two tools of two servers whose names have the same function key (`fn_key`) and are
NOT the same name. With --labels, only the pairs judged "same function" in that file count.
Corrected on 29 December 2026: every pair of servers counts once per inventory (it was counted once
per shared function), identical names are no longer near-duplicates, and a lone `query`, `find` or
`search`, or `open` next to `navigate`, no longer share a key.
"""
import argparse, collections, gzip, json, math, os, re, statistics, sys
from itertools import combinations
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BANDS = ["2-4", "5-9", "10+"]

# --- Function key: brand/namespace prefixes removed, a closed list of synonyms folded -----------------
PREFIX = {"browser", "playwright", "puppeteer", "chrome", "devtools", "github", "gh", "mcp", "page", "pw",
          "supabase", "firecrawl", "tavily", "brave", "notion", "sentry", "azure", "slack", "figma", "the", "a", "an"}
SYN = {"navigate": "goto", "goto": "goto", "visit": "goto", "screenshot": "screenshot",
       "snapshot": "snapshot", "click": "click", "fill": "type", "type": "type", "evaluate": "eval", "eval": "eval",
       "fetch": "fetch", "scrape": "fetch", "read": "get",
       "get": "get", "list": "list", "create": "create", "add": "create", "new": "create", "update": "update", "edit": "update",
       "delete": "delete", "remove": "delete", "close": "close", "hover": "hover", "press": "press", "key": "press",
       "select": "select", "upload": "upload", "wait": "wait", "console": "console", "messages": "console",
       "network": "network", "requests": "network", "resize": "resize", "tab": "tab", "tabs": "tab", "pages": "tab",
       "take": None, "web": None, "url": None, "to": None, "for": None, "of": None, "file": "file", "files": "file",
       "issue": "issue", "issues": "issue", "docs": "docs", "documentation": "docs", "library": "docs"}
# Synonyms only when the name also says WHAT is searched ("search_docs" / "query-docs"). Alone, `query`
# (SQL), `find` (in a page) and `search` (the web) are different functions.
LOOKUP = {"search", "query", "find"}


def norm(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def fn_key(name):
    w = [x for x in re.split(r"[^a-z0-9]+|(?<=[a-z])(?=[0-9])", re.sub(r"([a-z])([A-Z])", r"\1_\2", name).lower()) if x]
    out = {SYN.get(x, x) for x in w if x not in PREFIX} - {None}
    if out - LOOKUP and out & LOOKUP:
        out = (out - LOOKUP) | {"search"}
    return frozenset(out)


# --- One inventory: {server ident: [tool names]} ------------------------------------------------------
def exact_collisions(inv):
    """({normalised name: servers}, {pairs of servers sharing at least one name})"""
    owner = collections.defaultdict(set)
    for ident, names in inv.items():
        for n in names:
            owner[norm(n)].add(ident)
    coll = {n: o for n, o in owner.items() if len(o) > 1}
    return coll, {p for o in coll.values() for p in combinations(sorted(o), 2)}


def pair_id(a, ta, b, tb):
    return frozenset([(a, ta), (b, tb)])


def near_duplicates(inv, same=None):
    """{pair of servers: {"name / name", …}}. `same`: pairs of tools judged to be the same function."""
    out = collections.defaultdict(set)
    for a, b in combinations(sorted(inv), 2):
        keys = collections.defaultdict(list)
        for t in inv[b]:
            keys[fn_key(t)].append(t)
        for x in inv[a]:
            k = fn_key(x)
            for y in keys.get(k, []) if k else []:
                if norm(x) != norm(y) and (same is None or pair_id(a, x, b, y) in same):
                    out[(a, b)].add(f"{x} / {y}")
    return dict(out)


def count_pairs(per_inventory):
    """Each pair of servers counts once per inventory, however many tools it shares."""
    c = collections.Counter()
    for pairs in per_inventory:
        c.update(set(pairs))
    return c


def wilson(k, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return 100 * (c - h) / d, 100 * (c + h) / d


def share(k, n):
    lo, hi = wilson(k, n)
    return f"{k} / {n} ({100 * k / n:.1f} %, 95 % interval {lo:.0f}–{hi:.0f} %)"


def size_band(n):
    return "2-4" if n < 5 else "5-9" if n < 10 else "10+"


# --- Files --------------------------------------------------------------------------------------------
def load(path):
    with (gzip.open(path, "rt") if path.endswith(".gz") else open(path)) as f:
        d = json.load(f)
    return [r for r in (d["results"] if isinstance(d, dict) else d) if r.get("status", "ok") == "ok"]


def main():
    import analyze_mcp_configs as A
    import pressure_scope as P
    ap = argparse.ArgumentParser()
    ap.add_argument("configs"); ap.add_argument("local")
    ap.add_argument("--remote"); ap.add_argument("--sample"); ap.add_argument("--labels")
    a = ap.parse_args()
    tools = {r["ident"]: r for r in load(a.local)}
    for path in filter(None, (a.remote, a.sample)):
        for r in load(path):
            m = re.match(r"https?://([^/?#]+)([^?#]*)", r["url"])
            tools.setdefault(f"remote:{m.group(1).lower()}{m.group(2) or '/'}", r)
    names = {i: [t["name"] for t in r.get("tools") or [] if t.get("name")] for i, r in tools.items()}

    inv, seen = [], set()
    for l in open(a.configs):
        r = json.loads(l)
        if not r["servers"] or r["fork"] or r["example_path"]:
            continue
        key = tuple(sorted(A.ident(s) for s in r["servers"] if not s.get("disabled")))
        if key and key not in seen:
            seen.add(key); inv.append(key)
    installs = collections.Counter(i for l in inv for i in l)
    covered = sum(n for k, n in installs.items() if k in tools)
    print(f"servers with known tools: {len(tools)} | share of installations covered: {100*covered/sum(installs.values()):.1f} %")

    full, part, vol = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    for l in inv:
        known = {i: names[i] for i in l if i in tools}
        if len(l) < 2 or sum(i in tools for i in l) < 2:
            continue
        b = size_band(len(l))
        part[b].append(known)
        if all(i in tools for i in l):
            full[b].append(known)
            vol[b].append(sum(sum(len(x) for _, x in P.mcp_texts(tools[i])[0]) for i in l))

    print("\nFULLY resolved inventories (tools of all servers known):")
    for b in BANDS:
        if full[b]:
            print(f"  {b:5} exact tool-name collision: {share(sum(bool(exact_collisions(i)[0]) for i in full[b]), len(full[b]))}"
                  f" | median text read {int(statistics.median(vol[b]))} chars")
    print("PARTIALLY resolved inventories (collisions between known servers, lower bound):")
    for b in BANDS:
        if part[b]:
            print(f"  {b:5} collision: {share(sum(bool(exact_collisions(i)[0]) for i in part[b]), len(part[b]))}")
    every = [i for b in BANDS for i in full[b]]
    print("\ncolliding names, inventories:", collections.Counter(n for i in every for n in exact_collisions(i)[0]).most_common(20))
    print("colliding server pairs, inventories:", count_pairs(exact_collisions(i)[1] for i in every).most_common(15))

    same = None
    if a.labels:
        L = json.load(open(a.labels))["pairs"]
        same = {pair_id(x["a"], x["tool_a"], x["b"], x["tool_b"]) for x in L if x["same_function"]}
        judged = {pair_id(x["a"], x["tool_a"], x["b"], x["tool_b"]) for x in L}
        cand = {pair_id(p[0], x.split(" / ")[0], p[1], x.split(" / ")[1]) for i in every for p, ex in near_duplicates(i).items() for x in ex}
        print(f"\npairs of tools with the same key in these inventories: {len(cand)}, judged same function: {len(cand & same)}, "
              f"judged different: {len(cand & judged - same)}, not judged (not counted): {len(cand - judged)}")
    for title, s in [("rule alone", None)] + ([("rule + judged pairs", same)] if a.labels else []):
        print(f"\nnear-duplicates (same function, different names), fully resolved inventories, {title}:")
        res = {b: [near_duplicates(i, s) for i in full[b]] for b in BANDS}
        for b in BANDS + ["all"]:
            r = sum(res.values(), []) if b == "all" else res[b]
            if r:
                print(f"  {b:5} at least one: {share(sum(map(bool, r)), len(r))}")
        r = sum(res.values(), []); pairs = count_pairs(r)
        assert not pairs or max(pairs.values()) <= sum(map(bool, r))
        if pairs:
            top = pairs.most_common(1)[0][0]
            print(f"  inventories whose only near-duplicate is {' + '.join(top)}: {sum(set(x) == {top} for x in r)}")
        print("  most frequent pairs (inventories):")
        for p, n in pairs.most_common(10):
            print(f"  {n:4}  {p}  ex. {sorted(set().union(*(x.get(p, set()) for x in r)))[:4]}")


if __name__ == "__main__":
    main()
