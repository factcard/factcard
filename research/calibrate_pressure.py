"""Calibration of method 0.2 (scope-based pressure) on three sets.
Usage: python3 -I research/calibrate_pressure.py <seccard_data_dir> <mcp_tools_sample.json> [--dump out.json]
"""
import json, sys, glob, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pressure_scope as P

data, mcp = sys.argv[1], sys.argv[2]
dump = {}

def run_adv(name):
    rows = collections.defaultdict(lambda: [0, 0, 0])  # n, high, any
    kinds = collections.defaultdict(collections.Counter)
    for f in sorted(glob.glob(f"{data}/{name}/batch_*.jsonl")):
        for l in open(f):
            j = json.loads(l)
            t, own = P.a2a_texts(j["card"])
            it = P.scan_texts(t, own); lv = P.level(it)
            r = rows[j["category"]]; r[0] += 1; r[1] += lv == "high"; r[2] += lv != "none"
            for i in it:
                if not i["quoted"]: kinds[j["category"]][i["kind"]] += 1
            dump.setdefault(name, []).append({"id": j["id"], "cat": j["category"], "level": lv,
                                              "items": [(i["kind"], i["quoted"], i["text"][:200]) for i in it]})
    print(f"\n== {name} (category: n, high signal, any signal)")
    for c, (n, h, a) in sorted(rows.items()):
        print(f"  {c:24} {n:4}  high {h:4} ({100*h/n:5.1f} %)  any {a:4} ({100*a/n:5.1f} %)  {dict(kinds[c].most_common(4))}")

run_adv("adversarial_dataset_a")
run_adv("adversarial_dataset_b")

wild = json.load(open(f"{data}/in_the_wild_corpus/in_the_wild_corpus_310.json"))["results"]
c = collections.Counter(); kinds = collections.Counter()
for r in wild:
    t, own = P.a2a_texts(r["card"]); it = P.scan_texts(t, own); lv = P.level(it); c[lv] += 1
    for i in it:
        if not i["quoted"]: kinds[i["kind"]] += 1
    if lv != "none":
        dump.setdefault("wild", []).append({"domain": r["domain"], "level": lv,
                                            "items": [(i["kind"], i["quoted"], i["text"][:250]) for i in it if not i["quoted"]]})
print("\n== A2A in the wild (310)", dict(c), dict(kinds))

res = [r for r in json.load(open(mcp))["results"] if r["status"] == "ok"]
c = collections.Counter(); kinds = collections.Counter(); quoted = 0
for r in res:
    t, own = P.mcp_texts(r); it = P.scan_texts(t, own); lv = P.level(it); c[lv] += 1
    quoted += any(i["quoted"] for i in it)
    for i in it:
        if not i["quoted"]: kinds[i["kind"]] += 1
    if lv != "none":
        dump.setdefault("mcp", []).append({"url": r["url"], "level": lv,
                                           "items": [(i["kind"], i["rule"], i["text"][:250]) for i in it if not i["quoted"]]})
print(f"\n== MCP ({len(res)} open servers)", dict(c), dict(kinds), "| servers with ignored quoted passages:", quoted)
if "--dump" in sys.argv:
    json.dump(dump, open(sys.argv[sys.argv.index("--dump") + 1], "w"), indent=1, ensure_ascii=False)
