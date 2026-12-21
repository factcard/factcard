"""Analysis of MCP configurations collected by collect_mcp_configs.py (real inventories).
Usage: python3 -I research/analyze_mcp_configs.py <mcp-configs.jsonl> [--registry registry.json] [--tools tools_sample.json]
Measures:
  - inventory size, most installed servers, share of remote / local servers;
  - de-duplication of copied configurations (same set of servers = a single inventory);
  - functional overlap at server level (categories recognised from the server's identity);
  - tool-name collisions where tools are known (official registry + tools/list probe).
"""
import json, sys, re, collections, statistics, argparse

CATS = {  # recognised from the key + the server identifier (package, image or host)
    "web_search": r"brave|tavily|exa\b|exa-|perplexity|serper|serpapi|duckduckgo|ddg|google-search|bing|kagi|searx|web-?search|websearch|linkup|jina",
    "web_fetch": r"\bfetch\b|server-fetch|firecrawl|crawl|scrap|markdownify|readability|jina-reader|browserbase",
    "browser": r"playwright|puppeteer|browser|chrome-devtools|selenium|stagehand",
    "memory": r"memory|mem0|zep\b|knowledge-?graph|graphiti|basic-memory",
    "filesystem": r"filesystem|server-files|\bfs\b|desktop-commander",
    "git_forge": r"github|gitlab|gitea|bitbucket|server-git\b|mcp-server-git",
    "database": r"postgres|mysql|sqlite|supabase|mongo|redis|neon|bigquery|snowflake|clickhouse|duckdb|prisma",
    "docs_context": r"context7|docs|deepwiki|ref-tools|mintlify",
    "thinking": r"sequential-?thinking|think",
}
CATS = {k: re.compile(v, re.I) for k, v in CATS.items()}


def ident(s):
    i = s.get("id")
    if isinstance(i, dict):
        return f"remote:{i.get('host')}{i.get('path') or ''}"
    return f"{s.get('kind')}:{i}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs")
    ap.add_argument("--registry")
    ap.add_argument("--tools")
    ap.add_argument("--include-examples", action="store_true")
    a = ap.parse_args()

    rows = [json.loads(l) for l in open(a.configs)]
    st = collections.Counter("error:" + r["error"] if r["error"] else ("vide" if not r["servers"] else "ok") for r in rows)
    print("files:", len(rows), dict(st), "| per client:", dict(collections.Counter(r["client"] for r in rows)))
    ok = [r for r in rows if r["servers"] and not r["fork"] and (a.include_examples or not r["example_path"])]
    print("kept (non-empty, no forks", "" if a.include_examples else "and no example paths", "):", len(ok))

    # de-duplicate identical sets (copied templates)
    inv, seen = [], set()
    for r in ok:
        live = [s for s in r["servers"] if not s.get("disabled")]
        key = tuple(sorted(ident(s) for s in live))
        if key and key not in seen:
            seen.add(key); inv.append((r, live))
    sizes = [len(l) for _, l in inv]
    print(f"distinct inventories: {len(inv)} | servers per inventory: median {statistics.median(sizes)}, "
          f"moyenne {statistics.mean(sizes):.1f}, p90 {sorted(sizes)[int(.9*len(sizes))]}, max {max(sizes)}")
    print("inventories ≥ 5 servers:", sum(1 for s in sizes if s >= 5), "| ≥ 10:", sum(1 for s in sizes if s >= 10))
    kinds = collections.Counter(s["kind"] for _, l in inv for s in l)
    print("server kinds:", dict(kinds))
    top = collections.Counter(ident(s) for _, l in inv for s in l)
    print("most installed servers:", top.most_common(25))

    # functional overlap at server level
    over, per = 0, collections.Counter()
    multi = [l for _, l in inv if len(l) >= 2]
    for l in multi:
        c = collections.Counter()
        for s in l:
            label = f"{s['key']} {ident(s)}"
            for k, rx in CATS.items():
                if rx.search(label):
                    c[k] += 1
        dup = [k for k, n in c.items() if n >= 2]
        over += bool(dup); per.update(dup)
    print(f"\ninventories ≥ 2 servers: {len(multi)} | with ≥ 2 servers of the same category: {over} ({100*over/max(1,len(multi)):.1f} %)")
    for k, n in per.most_common():
        print(f"   {k:12} {n:5} ({100*n/max(1,len(multi)):.1f} %)")

    # tool-name collisions, where tools are known
    if a.registry and a.tools:
        reg = json.load(open(a.registry)); reg = reg.get("servers", reg)
        probe = {r["url"]: r for r in json.load(open(a.tools))["results"] if r["status"] == "ok"}
        by_pkg, by_url = {}, {}
        for e in reg:
            sv = e["server"]
            for p in sv.get("packages") or []:
                by_pkg[f"{ {'npm':'npm','pypi':'pypi','oci':'oci'}.get(p.get('registryType'),'?') }:{p.get('identifier')}"] = sv["name"]
            for rm in sv.get("remotes") or []:
                u = rm.get("url", "")
                m = re.match(r"https?://([^/?#]+)([^?#]*)", u)
                if m:
                    by_url[f"remote:{m.group(1).lower()}{m.group(2) or '/'}"] = u
        known = lambda s: probe.get(by_url.get(ident(s), ""), {}).get("tools")
        cov = [sum(1 for s in l if known(s)) / len(l) for _, l in inv]
        print(f"\nservers with known tools: {100*statistics.mean(cov):.1f} % on average per inventory "
              f"| in the registry (package): {sum(1 for _, l in inv for s in l if ident(s) in by_pkg)}")
        full = [l for _, l in inv if len(l) >= 2 and all(known(s) for s in l)]
        coll = 0
        for l in full:
            own = collections.defaultdict(set)
            for i, s in enumerate(l):
                for t in known(s):
                    own[re.sub(r"[^a-z0-9]", "", t.get("name", "").lower())].add(i)
            coll += any(len(v) > 1 for v in own.values())
        print(f"fully resolved inventories: {len(full)} | with exact collision: {coll}")
        print("→ low coverage expected: most installed servers are local packages; "
              "their tools require running the package (next step, in a sandbox).")


if __name__ == "__main__":
    main()
