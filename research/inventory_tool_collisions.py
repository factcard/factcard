"""Tool-name collisions in real inventories (published configurations), once tools are known.
Usage: python3 -I research/inventory_tool_collisions.py <mcp-configs.jsonl> <local_tools.json> <remote_tools.json> [tools_sample.json]
An inventory is "resolved" when the tools of all its servers are known; on partially resolved
inventories we also measure collisions between resolved servers (lower bound).
"""
import json, sys, os, re, collections, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_mcp_configs as A
import pressure_scope as P

norm = lambda n: re.sub(r"[^a-z0-9]", "", n.lower())

configs, local, remote = sys.argv[1], sys.argv[2], sys.argv[3]
tools = {}
for r in json.load(open(local))["results"]:
    if r["status"] == "ok":
        tools[r["ident"]] = r
for r in json.load(open(remote))["results"]:
    if r["status"] == "ok":
        m = re.match(r"https?://([^/?#]+)([^?#]*)", r["url"])
        tools[f"remote:{m.group(1).lower()}{m.group(2) or '/'}"] = r
if len(sys.argv) > 4:
    for r in json.load(open(sys.argv[4]))["results"]:
        if r["status"] == "ok":
            m = re.match(r"https?://([^/?#]+)([^?#]*)", r["url"])
            tools.setdefault(f"remote:{m.group(1).lower()}{m.group(2) or '/'}", r)

inv, seen = [], set()
for l in open(configs):
    r = json.loads(l)
    if not r["servers"] or r["fork"] or r["example_path"]:
        continue
    live = [s for s in r["servers"] if not s.get("disabled")]
    key = tuple(sorted(A.ident(s) for s in live))
    if key and key not in seen:
        seen.add(key); inv.append(live)

installs = collections.Counter(A.ident(s) for l in inv for s in l)
covered = sum(n for k, n in installs.items() if k in tools)
print(f"servers with known tools: {len(tools)} | share of installations covered: {100*covered/sum(installs.values()):.1f} %")

def size_band(n): return "2-4" if n < 5 else "5-9" if n < 10 else "10+"
full = collections.defaultdict(lambda: [0, 0, 0])   # n, with collision, of which product duplicate
part = collections.defaultdict(lambda: [0, 0])
names = collections.Counter(); pairs = collections.Counter(); vol = collections.defaultdict(list)
for l in inv:
    if len(l) < 2:
        continue
    res = [(A.ident(s), tools[A.ident(s)]) for s in l if A.ident(s) in tools]
    if len(res) < 2:
        continue
    owner = collections.defaultdict(set)
    for i, (idt, r) in enumerate(res):
        for t in r.get("tools") or []:
            owner[norm(t.get("name", ""))].add(idt)
    coll = {n: o for n, o in owner.items() if len(o) > 1}
    b = size_band(len(l))
    part[b][0] += 1; part[b][1] += bool(coll)
    if len(res) == len(l):
        full[b][0] += 1; full[b][1] += bool(coll)
        vol[b].append(sum(sum(len(x) for _, x in P.mcp_texts(r)[0]) for _, r in res))
        for n, o in coll.items():
            names[n] += 1; pairs[tuple(sorted(o))] += 1

print("\nFULLY resolved inventories (tools of all servers known):")
for b in ["2-4", "5-9", "10+"]:
    n, c, _ = full[b]
    if n:
        print(f"  {b:5} {n:5} inventories | exact tool-name collision: {c} ({100*c/n:.1f} %) | median text read {int(statistics.median(vol[b]))} chars")
print("PARTIALLY resolved inventories (collisions between known servers, lower bound):")
for b in ["2-4", "5-9", "10+"]:
    n, c = part[b]
    if n:
        print(f"  {b:5} {n:5} inventories | collision: {c} ({100*c/n:.1f} %)")
print("\ncolliding names (resolved inventories):", names.most_common(20))
print("colliding server pairs:", pairs.most_common(15))

# --- Near-collisions: same function, different names ------------------------------------------------
# Strip brand/namespace prefixes and compare the set of words in the name.
PREFIX = {"browser", "playwright", "puppeteer", "chrome", "devtools", "github", "gh", "mcp", "page", "pw",
          "supabase", "firecrawl", "tavily", "brave", "notion", "sentry", "azure", "slack", "figma", "the", "a", "an"}
SYN = {"navigate": "goto", "goto": "goto", "open": "goto", "visit": "goto", "screenshot": "screenshot",
       "snapshot": "snapshot", "click": "click", "fill": "type", "type": "type", "evaluate": "eval", "eval": "eval",
       "search": "search", "query": "search", "find": "search", "fetch": "fetch", "scrape": "fetch", "read": "get",
       "get": "get", "list": "list", "create": "create", "add": "create", "new": "create", "update": "update", "edit": "update",
       "delete": "delete", "remove": "delete", "close": "close", "hover": "hover", "press": "press", "key": "press",
       "select": "select", "upload": "upload", "wait": "wait", "console": "console", "messages": "console",
       "network": "network", "requests": "network", "resize": "resize", "tab": "tab", "tabs": "tab", "pages": "tab",
       "take": None, "web": None, "url": None, "to": None, "for": None, "of": None, "file": "file", "files": "file",
       "issue": "issue", "issues": "issue", "docs": "docs", "documentation": "docs", "library": "docs"}

def fn_key(name):
    w = [x for x in re.split(r"[^a-z0-9]+|(?<=[a-z])(?=[0-9])", re.sub(r"([a-z])([A-Z])", r"\1_\2", name).lower()) if x]
    out = set()
    for x in w:
        if x in PREFIX:
            continue
        y = SYN.get(x, x)
        if y:
            out.add(y)
    return frozenset(out)

near = collections.defaultdict(lambda: [0, 0]); near_pairs = collections.Counter(); near_ex = {}
for l in inv:
    if len(l) < 2:
        continue
    res = [(A.ident(s), tools[A.ident(s)]) for s in l if A.ident(s) in tools]
    if len(res) != len(l):
        continue
    owner = collections.defaultdict(dict)
    for idt, r in res:
        for t in r.get("tools") or []:
            k = fn_key(t.get("name", ""))
            if k:
                owner[k][idt] = t.get("name")
    hits = {k: o for k, o in owner.items() if len(o) > 1}
    b = size_band(len(l)); near[b][0] += 1; near[b][1] += bool(hits)
    for k, o in hits.items():
        p = tuple(sorted(o)); near_pairs[p] += 1
        near_ex.setdefault(p, set()).add(" / ".join(o[x] for x in sorted(o)))
print("\nnear-collisions (same function, different names) in fully resolved inventories:")
for b in ["2-4", "5-9", "10+"]:
    n, c = near[b]
    if n:
        print(f"  {b:5} {n:5} inventories | at least one near-collision: {c} ({100*c/n:.1f} %)")
print("most frequent pairs:")
for p, n in near_pairs.most_common(10):
    print(f"  {n:4}  {p}  ex. {sorted(near_ex[p])[:4]}")
