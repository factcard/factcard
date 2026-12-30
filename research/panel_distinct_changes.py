"""How many DISTINCT panel servers change their tool definitions over 7 and 14 days?
Reads the private archive (observatory/archive/panel), prints aggregates only.
Usage: python3 research/panel_distinct_changes.py [last day, default: latest]

Denominator: servers that answered on both the first and the last day of the window.
"changed at least once": a substantive change between two of their successive answers in the window
(digits set aside). "different at the end": last definition compared with the first one.
"""
import collections, datetime as dt, functools, glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "observatory")]
import daily as D
from inventory_tool_collisions import share

PANEL = os.path.join(D.ARCH, "panel")


@functools.lru_cache(None)
def compare(a, b):
    """(substantive change, change of the text the model reads)"""
    if a == b:
        return False, False
    x, y = D.load_blob(a), D.load_blob(b)
    if D.change_kind(x, y) != "substantive":
        return False, False
    return True, D.change_scope(x, y)[0]


def window(states, days):
    """{server: (number of changes, number of text changes, different at the end, text different at the end)}"""
    first, last = states[days[0]], states[days[-1]]
    ok = lambda h: h is not None and not h.startswith("!")
    out = {}
    for u in first:
        if ok(first[u]) and ok(last.get(u)):
            seen = [states[d][u] for d in days if ok(states[d].get(u))]
            steps = [compare(a, b) for a, b in zip(seen, seen[1:])]
            out[u] = (sum(s for s, _ in steps), sum(t for _, t in steps)) + compare(first[u], last[u])
    return out, sum(ok(h) for h in first.values())


def main():
    names = sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(PANEL, "days", "*.json")))
    end = sys.argv[1] if len(sys.argv) > 1 else names[-1]
    names = [d for d in names if d <= end]
    states = {d: json.load(open(os.path.join(PANEL, "days", d + ".json"))) for d in names}
    back = lambda d, k: str(dt.date.fromisoformat(d) - dt.timedelta(days=k))
    print(f"passes: {names[0]} to {names[-1]} ({len(names)})")
    for k in (7, 14, (dt.date.fromisoformat(names[-1]) - dt.date.fromisoformat(names[0])).days):
        res = []
        for e in names:
            if back(e, k) in states:
                days = [d for d in names if back(e, k) <= d <= e]
                r, start = window(states, days)
                res.append((days, r, start))
        print(f"\n== {k} days, {len(res)} window(s) (they overlap)")
        for i, label in enumerate(("changed at least once", "  text read by the model changed at least once",
                                   "different at the end", "  text different at the end")):
            v = [100 * sum(bool(x[i]) for x in r.values()) / len(r) for _, r, _ in res]
            print(f"  {label:46} {min(v):.1f} to {max(v):.1f} %, mean {sum(v)/len(v):.1f} %")
        days, r, start = res[-1]
        n = len(r)
        print(f"  latest window {days[0]} to {days[-1]}: {start} answered at the start, {n} also at the end ({start - n} lost)")
        for i, label in enumerate(("changed at least once", "text changed at least once", "different at the end", "text different at the end")):
            print(f"    {label}: {share(sum(bool(x[i]) for x in r.values()), n)}")
        c = sorted((x[0] for x in r.values()), reverse=True); total = sum(c)
        dist = collections.Counter(min(x, 5) for x in c)
        print("    changes per server:", ", ".join(f"{j}{'+' if j == 5 else ''}: {dist[j]}" for j in range(6)))
        print(f"    {total} changes; most active 1 % of servers ({round(n*.01)}): {100*sum(c[:round(n*.01)])/total:.0f} %, "
              f"most active 10 % ({round(n*.1)}): {100*sum(c[:round(n*.1)])/total:.0f} %")


if __name__ == "__main__":
    main()
