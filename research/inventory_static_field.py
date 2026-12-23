"""Static checks of `factcard inventory` (configuration only, no server started) run on the public
MCP configurations collected by collect_mcp_configs.py. Aggregates only: no repository, path or
server key is printed.

Same filtering as analyze_mcp_configs.py: non-empty files, no forks, no example paths, disabled
servers dropped, identical server sets counted once (copied templates).
Usage: python3 -I research/inventory_static_field.py docs/data/raw/2026-12-mcp-configs.jsonl
"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tool"))
from factcard import inventory as I  # noqa: E402
from factcard.config import ident  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_mcp_configs import ident as dedup_ident  # noqa: E402  (same de-duplication as the inventory note)


def rec(s):
    i = s.get("id")
    if isinstance(i, dict):
        i = f"{i.get('host')}{i.get('path') or ''}" if i.get("host") else None
    return {"key": s.get("key") or "", "kind": s.get("kind"), "id": i, "transport": s.get("transport"),
            "disabled": bool(s.get("disabled"))}


def band(n):
    return "1" if n == 1 else "2-4" if n < 5 else "5-9" if n < 10 else "10+"


def main(path):
    rows = [json.loads(line) for line in open(path)]
    kept = [r for r in rows if r["servers"] and not r["fork"] and not r["example_path"]]
    seen, invs = set(), []
    for r in kept:
        raw = [s for s in r["servers"] if not s.get("disabled")]
        key = tuple(sorted(dedup_ident(s) for s in raw))
        live = [rec(s) for s in raw]
        if key and key not in seen:
            seen.add(key)
            invs.append(live)
    per = collections.defaultdict(collections.Counter)
    miss_pkg, dup_prod, comp_cat, comp_pairs = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    installs_missing = 0
    for live in invs:
        doc = I.build([{"client": "-", "path": "-", "servers": live}])
        f, b = doc["findings"], band(len(live))
        groups = [b, "all"] + (["5+"] if len(live) >= 5 else [])
        for g in groups:
            per[g]["n"] += 1
        flags = {"missing": bool(f["missingPackages"]), "duplicate": bool(f["duplicateProducts"]),
                 "competing": bool(f["competing"])}
        flags["any"] = any(flags.values())
        flags["review"] = doc["summary"]["severity"] != "none"
        for k, v in flags.items():
            for g in groups:
                per[g][k] += v
        for m in f["missingPackages"]:
            miss_pkg[m["package"]] += 1
            installs_missing += 1
        for d in f["duplicateProducts"]:
            dup_prod[d["product"] if not d["product"].startswith(("npm:", "pypi:", "oci:", "remote:", "binary:")) else "(same identifier twice)"] += 1
        for c in f["competing"]:
            comp_cat[c["category"]] += 1
    print(f"configuration files: {len(rows)} | kept (non-empty, no forks, no example paths): {len(kept)} | distinct inventories: {len(invs)}")
    print("\nshare of inventories with each finding (static checks only):")
    print(f"  {'servers':8} {'n':>6} {'cannot start':>13} {'installed twice':>16} {'competing':>10} {'any':>6}")
    for b in ("1", "2-4", "5-9", "10+", "5+", "all"):
        c = per[b]
        pct = lambda k: f"{100 * c[k] / max(1, c['n']):5.1f} %"
        print(f"  {b:8} {c['n']:6} {pct('missing'):>13} {pct('duplicate'):>16} {pct('competing'):>10} {pct('any'):>6}")
    print(f"\nservers that cannot start (installations in distinct inventories): {installs_missing}", dict(miss_pkg))
    print("products installed twice (inventories):", dup_prod.most_common(12))
    print("competing categories (inventories):", comp_cat.most_common())


if __name__ == "__main__":
    main(sys.argv[1])
