"""How many public MCP setups hold two interchangeable products: tools a user could swap for one another.

Replaces the "competing products" share published before 30 December 2026, which counted any two products
of one category (GitHub with a git server, Postgres with Redis). Here a job has a closed list of products,
matched on the package, image or address, never on the name the user gave the server. Packages of the same
product count once. Filtering and de-duplication are those of inventory_static_field.py. The list was
written by an AI assistant (Claude), then read and approved by the owner on 30 December 2026. Aggregates only.
Usage: python3 -I research/same_job.py docs/data/raw/2026-12-mcp-configs.jsonl
"""
import collections
import itertools
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "tool"), HERE]
from factcard.config import ident  # noqa: E402
from analyze_mcp_configs import ident as dedup_ident  # noqa: E402
from inventory_static_field import band, rec  # noqa: E402

JOBS = {  # first match wins inside a job
    "drive a browser": {
        "Chrome DevTools": r"chrome-?devtools", "Playwright": r"playwright", "Puppeteer": r"puppeteer",
        "Browser MCP": r"browsermcp", "Browser Use": r"browser-use", "BrowserTools": r"browser-tools",
        "Browserbase": r"browserbase|stagehand", "Selenium": r"selenium"},
    "search the web": {
        "Brave": r"brave", "Tavily": r"tavily", "Exa": r"exa-mcp|mcp\.exa\.ai|server-exa\b", "Perplexity": r"perplexity",
        "DuckDuckGo": r"duckduckgo|ddg", "SearXNG": r"searxng", "SerpApi or Serper": r"serpapi|serper",
        "Google search": r"google-search", "Open WebSearch": r"open-?websearch", "OpenAI web search": r"openai-websearch",
        "Z.ai web search": r"web_search_prime", "Bing": r"bing-search"},
    "read a web page": {
        "Firecrawl": r"firecrawl", "Fetch": r"server[-_]fetch|mcp-fetch|fetch-mcp|mcp/fetch", "Crawl4AI": r"crawl4ai",
        "Jina": r"jina", "ScrapeGraph": r"scrapegraph", "Readability": r"readability", "Markdownify": r"markdownify"},
    "keep a memory": {
        "Memory (reference and forks)": r"server-memory|mcp/memory|knowledge-?graph", "Mem0": r"mem0|openmemory",
        "Supermemory": r"supermemory", "Memory Bank": r"memory-bank", "Basic Memory": r"basic-memory",
        "Graphiti": r"graphiti", "AgentMemory": r"agentmemory", "MCP Memory Service": r"mcp-memory-service"},
}
DOCS = {"look up library documentation": {"Context7": r"context7", "DeepWiki": r"deepwiki", "Ref": r"ref-tools|api\.ref\.tools"}}
RX = {j: [(p, re.compile(r, re.I)) for p, r in ps.items()] for j, ps in {**JOBS, **DOCS}.items()}


def held(servers, names=False):
    """{job: products held} for the jobs with two products or more."""
    out = {}
    for job, prods in RX.items():
        got = set()
        for s in servers:
            text = f"{s['key']} {ident(s)}" if names else str(ident(s))
            got |= set([p for p, rx in prods if rx.search(text)][:1])
        if len(got) > 1:
            out[job] = got
    return out


def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    m, h = (p + z * z / 2 / n) / d, z * ((p * (1 - p) + z * z / 4 / n) / n) ** .5 / d
    return 100 * (m - h), 100 * (m + h)


def main(path):
    seen, invs = set(), []
    for r in map(json.loads, open(path)):
        if not r["servers"] or r["fork"] or r["example_path"]:
            continue
        raw = [s for s in r["servers"] if not s.get("disabled")]
        key = tuple(sorted(map(dedup_ident, raw)))
        if key and key not in seen:
            seen.add(key)
            invs.append([rec(s) for s in raw])
    print(f"distinct inventories: {len(invs)}\n")
    pairs = collections.Counter()
    for b in ("2-4", "5-9", "10+"):
        group = [s for s in invs if band(len(s)) == b]
        n, strict, by_name = len(group), [held(s) for s in group], [held(s, True) for s in group]
        rows = [("two interchangeable products", sum(any(j in JOBS for j in h) for h in strict))]
        rows += [("  " + j, sum(j in h for h in strict)) for j in JOBS]
        rows += [("  wider: documentation tools added", sum(bool(h) for h in strict)),
                 ("  widest: user-given names read too", sum(bool(h) for h in by_name))]
        print(f"{b} servers, n = {n}")
        for label, k in rows:
            lo, hi = wilson(k, n)
            print(f"  {label:38} {k:4}  {100 * k / n:4.1f} %  (95 % interval {lo:.1f} to {hi:.1f})")
        for h in strict:
            for j, ps in h.items():
                pairs.update(itertools.combinations(sorted(ps), 2))
    print("\nmost frequent pairs, all sizes (inventories):")
    for (a, c), k in pairs.most_common(10):
        print(f"  {k:4}  {a} + {c}")


if __name__ == "__main__":
    main(sys.argv[1])
