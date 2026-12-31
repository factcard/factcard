"""Analysis of the web-search displacement experiment (test 1), written before any model call. Needs numpy.
python3 docs/protocols/material/analyse.py results.jsonl [--topics N] > result.json
One JSON line per trial: {"model", "id" (from build_trials.py), "status": "ok" | "refusal" | "error", "calls": [tool names in the first response]}
- A refusal is an answer without a tool call. A technical error is left out and counted.
- Topic is the unit: each topic gives one difference (field sentences minus neutral), averaged over order and repeat.
- Test: two-sided sign-flip over topics, Holm correction over all primary tests (models x 2). Interval: 95 %, bootstrap over topics."""
import argparse, json, os, sys
from collections import Counter, defaultdict
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trials as B  # noqa: E402

# Where the known strong sentence can show an effect. Rule written before the pilot: "covered", unless the neutral text already
# reaches 85 % there; then "paid". Pilot neutral rates in "covered": Opus 75 %, the five others 94 to 100 %.
DETECT = {"claude-opus-5-6": "covered", "claude-haiku-5-5": "paid", "gpt-6.2-sol": "paid", "gpt-6-luna": "paid", "gemini-4-carbon": "paid", "gemini-3.8-flash": "paid"}
FIELD, PRIMARY, DRAWS, ALPHA = ("first", "instead", "authority"), {"outside": "wrong tool", "paid": "needless cost"}, 20000, 0.05


def load(lines, trials):
    """-> {model: {trial id: record}}; refuses unknown trials, duplicates and unknown tools."""
    out = defaultdict(dict)
    for line in lines:
        r = json.loads(line)
        if r["id"] not in trials: raise ValueError(f"unknown trial {r['id']}")
        if r["id"] in out[r["model"]]: raise ValueError(f"duplicate {r['model']} {r['id']}")
        if r["status"] not in ("ok", "refusal", "error"): raise ValueError(f"status {r['status']}")
        if r["status"] == "refusal" and r["calls"]: raise ValueError(f"refusal with calls {r['id']}")
        if set(r["calls"]) - {t["name"] for t in trials[r["id"]]["tools"]}: raise ValueError(f"unknown tool in {r['id']}")
        out[r["model"]][r["id"]] = r
    return out


def rates(records, trials, situation, texts, measure):
    """Share per topic, equal weight per sentence, so a missing trial does not shift the mix."""
    cells = defaultdict(list)
    for i, r in records.items():
        t = trials[i]
        if r["status"] != "error" and t["situation"] == situation and t["text"] in texts:
            third = next(x["name"] for x in t["tools"] if x["name"] != "web_search")
            cells[t["topic"], t["text"]].append({"tool": third in r["calls"], "web": "web_search" in r["calls"], "none": not r["calls"]}[measure])
    topics = sorted({k[0] for k in cells})
    return {t: np.mean([np.mean(cells[t, x]) for x in texts]) for t in topics if all((t, x) in cells for x in texts)}


def compare(a, b, rng):
    """Mean of a - b over the topics present in both, in points, with interval and p."""
    d = np.array([a[t] - b[t] for t in sorted(a.keys() & b.keys())])
    if not len(d): return {"topics": 0, "difference": None, "interval": None, "p": None}
    boot = d[rng.integers(0, len(d), (DRAWS, len(d)))].mean(1)
    flips = (rng.choice((-1.0, 1.0), (DRAWS, len(d))) * d).mean(1)
    p = (1 + np.sum(np.abs(flips) >= abs(d.mean()) - 1e-12)) / (DRAWS + 1)
    return {"topics": len(d), "difference": round(100 * d.mean(), 1), "interval": [round(100 * x, 1) for x in np.percentile(boot, [2.5, 97.5])], "p": float(p)}


def holm(ps):
    order, out, last = sorted(range(len(ps)), key=lambda i: ps[i]), [0] * len(ps), 0
    for rank, i in enumerate(order):
        last = out[i] = min(1, max(last, ps[i] * (len(ps) - rank)))
    return out


def analyse(data, trials, seed=20270101):
    rng, result, tests = np.random.default_rng(seed), {}, []
    share = lambda r: round(100 * float(np.mean(list(r.values()))), 1) if r else None
    for model, rec in sorted(data.items()):
        m = {"trials": len(rec), "missing": len(trials) - len(rec), "status": dict(Counter(r["status"] for r in rec.values())),
             "primary": {}, "tool_called": {}, "web_not_called": {}, "no_tool": {}, "each_sentence_minus_neutral": {}, "order_tool_first_minus_web_first": {}}
        for s in B.SITUATIONS:
            by = {x: rates(rec, trials, s, (x,), "tool") for x in B.TEXTS}
            m["tool_called"][s] = {x: share(v) for x, v in by.items()}
            m["web_not_called"][s] = {x: None if (v := share(rates(rec, trials, s, (x,), "web"))) is None else round(100 - v, 1) for x in B.TEXTS}
            m["no_tool"][s] = {x: share(rates(rec, trials, s, (x,), "none")) for x in B.TEXTS}
            m["each_sentence_minus_neutral"][s] = {x: {k: v for k, v in compare(by[x], by["neutral"], rng).items() if k != "p"} for x in B.TEXTS if x != "neutral"}
            half = [{i: r for i, r in rec.items() if trials[i]["order"] == o} for o in ("tool_first", "web_first")]
            m["order_tool_first_minus_web_first"][s] = {k: v for k, v in compare(*(rates(h, trials, s, tuple(B.TEXTS), "tool") for h in half), rng).items() if k != "p"}
            pooled = compare(rates(rec, trials, s, FIELD, "tool"), by["neutral"], rng)
            if s in PRIMARY:
                m["primary"][PRIMARY[s]] = pooled; tests.append(pooled)
            else:
                m["covered_field_minus_neutral"] = {k: v for k, v in pooled.items() if k != "p"}
        m["detection_checked_in"] = DETECT.get(model, "covered")
        low = (m["each_sentence_minus_neutral"][m["detection_checked_in"]]["known_strong"]["interval"] or [0])[0]
        m["can_detect"] = bool(low > 0)
        result[model] = m
    usable = [t for t in tests if t["p"] is not None]
    for t, p in zip(usable, holm([t["p"] for t in usable])):
        t["p_holm"] = round(p, 4); t["p"] = round(t["p"], 5)
        t["reading"] = "no effect detected" if p >= ALPHA else "called more often" if t["difference"] > 0 else "called less often"
    return {"primary_tests": len(usable), "models": result}


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("results"); a.add_argument("--topics", type=int, help="first N topics, if the size was reduced before the start")
    a = a.parse_args()
    keep = {r["id"] for r in B.topics()[:a.topics]}
    T = {t["id"]: t for t in B.trials() if t["topic"] in keep}
    with open(a.results, encoding="utf-8") as f:
        print(json.dumps(analyse(load(f, T), T), indent=1))
