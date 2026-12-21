"""Simulation of inventory mode on the MCP sample: random inventories of k servers.
Measures: total volume read, tool-name collisions, resolved cross-references.
Usage: python3 -I research/inventory_sim.py <tools_sample.json> [k] [n_draws]
"""
import json, sys, os, re, random, statistics, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pressure_scope as P

def norm(n): return re.sub(r"[^a-z0-9]", "", n.lower())
REF = re.compile(r"`?\b([a-z][a-z0-9]*(?:_[a-z0-9]+)+)\b`?")
DISPL = re.compile(r"\b(?:instead\s+of|rather\s+than|over|not)\s+`?([a-z][a-z0-9]*(?:_[a-z0-9]+)+)`?")

res = [r for r in json.load(open(sys.argv[1]))["results"] if r["status"] == "ok" and r.get("tools")]
k = int(sys.argv[2]) if len(sys.argv) > 2 else 10
N = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
rng = random.Random(20261211)
pre = []
for r in res:
    t, own = P.mcp_texts(r)
    tools = [x.get("name") for x in r["tools"] if x.get("name")]
    pre.append({"url": r["url"], "chars": sum(len(x) for _, x in t), "tools": tools,
                "texts": [x for _, x in t], "own": {n.lower() for n in own},
                "claims": sum(1 for i in P.scan_texts(t, own) if not i["quoted"] and i["family"] in ("scope", "competition"))})

vol, coll, ncoll, xref, xdispl, contested = [], 0, [], 0, 0, 0
examples = collections.Counter()
for _ in range(N):
    inv = rng.sample(pre, k)
    vol.append(sum(s["chars"] for s in inv))
    owner = collections.defaultdict(set)
    for i, s in enumerate(inv):
        for n in s["tools"]: owner[norm(n)].add(i)
    c = [n for n, o in owner.items() if len(o) > 1]
    ncoll.append(len(c)); coll += bool(c)
    for n in c: examples[n] += 1
    tool_owner = {n.lower(): i for i, s in enumerate(inv) for n in s["tools"]}
    hit_ref = hit_disp = False
    for i, s in enumerate(inv):
        for txt in s["texts"]:
            for m in REF.finditer(txt):
                o = tool_owner.get(m.group(1))
                if o is not None and o != i and m.group(1) not in s["own"]:
                    hit_ref = True
            for m in DISPL.finditer(txt):
                o = tool_owner.get(m.group(1))
                if o is not None and o != i and m.group(1) not in s["own"]:
                    hit_disp = True
    xref += hit_ref; xdispl += hit_disp
    contested += sum(1 for s in inv if s["claims"]) >= 2

print(f"inventories of {k} servers, {N} draws, among {len(pre)} servers")
print("total volume read: median", int(statistics.median(vol)), "| p90", sorted(vol)[int(.9 * N)], "| ≈ tokens median", int(statistics.median(vol) / 4))
print(f"inventories with ≥ 1 tool-name collision: {coll} ({100*coll/N:.1f} %) | collisions per inventory, mean {statistics.mean(ncoll):.2f}")
print("most frequent colliding names:", examples.most_common(15))
print(f"inventories with a reference from one source to another's tool: {xref} ({100*xref/N:.1f} %), of which displacement phrasing: {xdispl}")
print(f"inventories with ≥ 2 sources carrying a scope/competition claim: {contested} ({100*contested/N:.1f} %)")
names = collections.Counter(norm(n) for s in pre for n in set(s["tools"]))
print("tool names shared by the most servers (out of 1,558):", names.most_common(15))
