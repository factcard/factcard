"""Commerce and payment signals in material the observatory already holds (no request is sent).

Usage: python3 -I research/measure_commerce.py DAY REGISTRY.json PROBE.json
DAY: a day of observatory/archive (panel and a2a). REGISTRY: output of download_mcp_registry.py.
PROBE: output of a registry sample probe ({"results": [{"url", "status", "tools", "instructions"}]}).

Word and tool-name screens only: they select candidates, they do not prove that anything is sold.
Hosts are printed only with --hosts, for private reading; the published output holds counts.
"""
import collections
import gzip
import json
import os
import re
import sys
import urllib.parse

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "observatory"), os.path.join(ROOT, "research")]
import daily as D  # noqa: E402
import framing_cues as F  # noqa: E402
import pressure_scope as P  # noqa: E402

TERMS = {"x402": r"\bx402\b", "UCP": r"\bucp\b|universal commerce protocol", "ACP": r"agentic commerce protocol",
         "AP2": r"\bap2\b|agent payments protocol"}
BUY = r"(^|_)(cart|basket|checkout)(_|$)|(place|create|submit)_?(\w+_)?order$|(^|_)(purchase|buy)_"
PRODUCT = r"(search|find|list|browse|get)_?(\w+_)?products?$|^product_?search|search_catalog"
SHOP_WORDS = (r"\b(shopping|add to cart|cart|product (?:search|catalog(?:ue)?)|search products?|place (?:an )?order|"
              r"e ?commerce|storefront|online (?:shop|store)|buy products?|retailer)\b")


def snake(x):
    return re.sub(r"[^a-z0-9]+", "_", re.sub(r"([a-z])([A-Z])", r"\1_\2", str(x)).lower()).strip("_")


def main(day, registry, probe, hosts=False):
    # 1. Registry: latest active servers, words in name, title and description
    reg = json.load(open(registry))["servers"]
    meta = lambda x: x["_meta"]["io.modelcontextprotocol.registry/official"]
    first = {}
    for x in reg:
        n = x["server"]["name"]
        first[n] = min(first.get(n, "9"), meta(x)["publishedAt"][:7])
    active = [x["server"] for x in reg if meta(x).get("isLatest") and meta(x).get("status") == "active"]
    by_month, total, names = {k: collections.Counter() for k in TERMS}, collections.Counter(), {k: set() for k in TERMS}
    for v in active:
        text = " ".join((v["name"], v.get("title") or "", v.get("description") or ""))
        total[first[v["name"]]] += 1
        for k, rx in TERMS.items():
            if re.search(rx, text, re.I):
                by_month[k][first[v["name"]]] += 1
                names[k].add(v["name"])
    print(f"registry: {len(active)} active servers")
    for k in TERMS:
        print(f"  mention {k}: {len(names[k])} servers, {len({n.split('/')[0] for n in names[k]})} namespaces")
    print("  x402 share of the servers first published each month (still active today):")
    for m in sorted(total)[-8:]:
        print(f"    {m}  {by_month['x402'][m]:5} of {total[m]:6}  {100 * by_month['x402'][m] / total[m]:.1f} %")

    # 2. Open MCP servers read by the observatory: panel of the day + registry sample outside the panel
    idx = json.load(open(os.path.join(D.ROOT if hasattr(D, "ROOT") else ROOT, "observatory/archive/panel/days", day + ".json")))
    S = {u: D.load_blob(h) for u, h in idx.items() if not h.startswith("!")}
    n_panel = len(S)
    S.update({x["url"]: D.canonical(x) for x in json.load(open(probe))["results"] if x["status"] == "ok"})
    groups, flagged, both = collections.defaultdict(lambda: [0, 0, 0]), [], []
    for u, c in sorted(S.items()):
        tools = [snake(t.get("name")) for t in c.get("tools") or []]
        texts, own = P.mcp_texts(c)
        full = " ".join(t for _, t in texts)
        buy, prod = any(re.search(BUY, t) for t in tools), any(re.search(PRODUCT, t) for t in tools)
        fr, pr = F.scan(texts), [i for i in P.scan_texts(texts, own) if not i["quoted"]]
        for g, on in (("all", True), ("buying tool", buy), ("product tool", prod), ("both", buy and prod),
                      ("mention x402", bool(re.search(TERMS["x402"], full, re.I))),
                      ("mention UCP", bool(re.search(TERMS["UCP"], full, re.I)))):
            if on:
                groups[g][0] += 1
                groups[g][1] += bool(fr)
                groups[g][2] += bool(pr)
        if buy and fr:
            flagged.append((u, fr))
        if buy and prod:
            both.append(u)
    print(f"\nopen MCP servers read: {len(S)} ({n_panel} panel, {len(S) - n_panel} registry sample)")
    for g, (n, f, p) in groups.items():
        print(f"  {g:14}{n:6} servers | framing flags {f:3} ({100 * f / n:.1f} %) | pressure flags {p:3} ({100 * p / n:.1f} %)")

    # 3. A2A cards of the day (both lists)
    idx = json.load(open(os.path.join(ROOT, "observatory/archive/a2a/days", day + ".json")))
    cards = {}
    for u, h in idx.items():
        if not h.startswith("!"):
            with gzip.open(os.path.join(ROOT, f"observatory/archive/a2a/blobs/{h[:2]}/{h}.json.gz"), "rt") as fh:
                c = json.load(fh)
            cards[u] = c.get("card", c)
    n, shops = collections.Counter(), []
    for u, c in cards.items():
        text = json.dumps(c, ensure_ascii=False)
        caps = c.get("capabilities")
        ext = [str(e.get("uri")) for e in (caps.get("extensions") or [] if isinstance(caps, dict) else []) if isinstance(e, dict)]
        for k, rx in TERMS.items():
            n["mention " + k] += bool(re.search(rx, text, re.I))
        n["declare an x402 extension"] += any("x402" in e.lower() for e in ext)
        n["declare an AP2 extension"] += any("ap2" in e.lower() for e in ext)
        words = " ".join(str(c.get(k)) for k in ("name", "description")) + " " + " ".join(
            f"{s.get('id')} {s.get('name')} {s.get('description')}" for s in c.get("skills") or [] if isinstance(s, dict))
        if re.search(SHOP_WORDS, re.sub(r"[_-]", " ", words), re.I):
            shops.append(u)
    print(f"\nA2A cards read: {len(cards)}")
    for k, v in n.items():
        print(f"  {k}: {v}")
    print(f"  shopping words in the name, description or skills (candidates to read): {len(shops)}")
    if hosts:
        print("\nPRIVATE both:", *both, sep="\n  ")
        print("PRIVATE A2A:", *shops, sep="\n  ")
        print("PRIVATE framing, buying tool:", *[(urllib.parse.urlsplit(u).hostname, fr) for u, fr in flagged], sep="\n  ")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--hosts"]
    main(*a, hosts="--hosts" in sys.argv)
