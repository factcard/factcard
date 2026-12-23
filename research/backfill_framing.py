"""Recomputes the selection-framing counts of past days in summary.jsonl with the current rule set.

The archive keeps every day's exact content (panel/days + a2a/days point to the stored blobs), so a
new rule set can be applied to past days exactly. Only days that already carry a "framing" count are
rewritten; the previous counts are kept next to them under "framing_<old method>" so nothing is lost.

Usage: python3 -I research/backfill_framing.py [archive_dir]   (default observatory/archive)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "observatory"))
import framing_cues as FC  # noqa: E402
import pressure_scope as R  # noqa: E402
import a2a as A2A  # noqa: E402


def blob(arch, kind, h):
    import gzip
    with gzip.open(os.path.join(arch, kind, "blobs", h[:2], h + ".json.gz"), "rt") as f:
        return json.load(f)


def families(texts):
    return {h[0] for h in FC.scan(texts)}


def counts(fams_by_key):
    out = {f: sum(f in s for s in fams_by_key.values()) for f in FC.FAMILIES}
    out["any"] = sum(bool(s) for s in fams_by_key.values())
    return out


def backfill(arch):
    path = os.path.join(arch, "summary.jsonl")
    lines = [json.loads(l) for l in open(path) if l.strip()]
    lists = A2A.panel_lists(json.load(open(A2A.PANEL)))
    cache = {}
    for line in lines:
        day = line["day"]
        pan = line.get("panel") or {}
        if "framing" in pan and pan.get("framing_method") != FC.METHOD:
            state = json.load(open(os.path.join(arch, "panel", "days", day + ".json")))
            fams = {}
            for url, h in state.items():
                if isinstance(h, str) and not h.startswith("!"):
                    if ("p", h) not in cache:
                        cache[("p", h)] = families(R.mcp_texts(blob(arch, "panel", h))[0])
                    fams[url] = cache[("p", h)]
            old = pan.get("framing_method", "0.1")
            pan["framing_" + old.replace(".", "_")] = pan["framing"]
            pan["framing"], pan["framing_method"] = counts(fams), FC.METHOD
        a = line.get("a2a") or {}
        if "framing" in a and a.get("framing_method") != FC.METHOD:
            state = json.load(open(os.path.join(arch, "a2a", "days", day + ".json")))
            fams = {}
            for d, h in state.items():
                if isinstance(h, str) and not h.startswith("!"):
                    if ("a", h) not in cache:
                        cache[("a", h)] = families(R.a2a_texts(blob(arch, "a2a", h))[0])
                    fams[d] = cache[("a", h)]
            targets = [(a, lists[0][1])] + [(a["lists"][lid], doms) for lid, doms in lists[1:]
                                            if lid in (a.get("lists") or {})]
            for summ, doms in targets:
                if "framing" not in summ:
                    continue
                old = summ.get("framing_method", "0.1")
                summ["framing_" + old.replace(".", "_")] = summ["framing"]
                summ["framing"] = counts({d: fams[d] for d in doms if d in fams})
                summ["framing_method"] = FC.METHOD
    with open(path + ".tmp", "w") as f:
        f.writelines(json.dumps(l, ensure_ascii=False, sort_keys=True) + "\n" for l in lines)
    os.replace(path + ".tmp", path)
    return lines


if __name__ == "__main__":
    for l in backfill(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "observatory", "archive")):
        p, a = l.get("panel") or {}, l.get("a2a") or {}
        if "framing" in p:
            print(l["day"], "MCP", p["framing_0_1"]["any"], "->", p["framing"]["any"],
                  "| A2A", a.get("framing_0_1", {}).get("any"), "->", a.get("framing", {}).get("any"),
                  {k: (v.get("framing_0_1", {}).get("any"), v.get("framing", {}).get("any"))
                   for k, v in (a.get("lists") or {}).items()})
