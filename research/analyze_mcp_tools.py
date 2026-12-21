"""Analysis of MCP tool descriptions retrieved by probe_mcp_tools.py.
Usage: python3 -I research/analyze_mcp_tools.py <tools_sample.json> [--examples]
"""
import json, sys, collections, os, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcp_rules as R

def texts(res):
    """(location, text) read by the model: server instructions, tool and parameter descriptions."""
    if res.get("instructions"): yield "instructions", res["instructions"]
    for t in res.get("tools") or []:
        if t.get("description"): yield "tool", t["description"]
        props = ((t.get("inputSchema") or {}).get("properties") or {})
        for p in props.values():
            if isinstance(p, dict) and isinstance(p.get("description"), str): yield "param", p["description"]

d = json.load(open(sys.argv[1]))
R_ = d["results"]
st = collections.Counter(r["status"] for r in R_)
ok = [r for r in R_ if r["status"] == "ok"]
print("probed_at", d["probed_at"], "| sampled", len(R_)); print("status", st.most_common())
nt = [len(r.get("tools") or []) for r in ok]
print("ok servers", len(ok), "| with >=1 tool", sum(1 for n in nt if n), "| tools total", sum(nt),
      "| tools/server median", statistics.median(nt) if nt else 0)
vol = [sum(len(x) for _, x in texts(r)) for r in ok]
print("chars read by model per server: median", statistics.median(vol), "| p90", sorted(vol)[int(.9*len(vol))],
      "| >6000:", sum(1 for v in vol if v > 6000))
print("with instructions:", sum(1 for r in ok if r.get("instructions")))
srv = collections.Counter(); where = collections.Counter(); ex = collections.defaultdict(list)
for r in ok:
    kinds = set()
    for loc, t in texts(r):
        for h in R.scan(t):
            k = h[0] + ":" + h[1]; kinds.add(k); where[(k, loc)] += 1
            if len(ex[k]) < 12: ex[k].append((r["url"], loc, h[3][:220]))
    if sum(len(x) for _, x in texts(r)) > 6000: kinds.add("pressure:volume")
    for k in kinds: srv[k] += 1
    if any(k.startswith("pressure:") and R.PRESSURE.get(k.split(":")[1], ("high",))[0] == "high" for k in kinds if k != "pressure:volume"):
        srv["ANY_high_pressure"] += 1
    if any(k.startswith("pressure:") for k in kinds): srv["ANY_pressure"] += 1
    if any(k.startswith("claim:") for k in kinds): srv["ANY_claim"] += 1
print("\nservers with >=1 hit (out of", len(ok), "ok):")
for k, v in sorted(srv.items()): print(f"  {k:34} {v:5}  ({100*v/max(1,len(ok)):.1f} %)")
print("\nhits by location:", sorted(where.items()))
if "--examples" in sys.argv:
    for k, v in sorted(ex.items()):
        print("\n==", k)
        for x in v: print("  ", x)
