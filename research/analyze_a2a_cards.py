#!/usr/bin/env python3
"""Aggregates the output of collect_a2a_cards.py (A2A Agent Cards published on GitHub).
Usage: python3 -I research/analyze_a2a_cards.py a2a-cards.jsonl [--hosts candidate-hosts.txt]
Prints aggregates only. With --hosts, also writes the public endpoint hosts declared by the cards
(one per line, sorted): candidates for a dated extension of the daily A2A panel. That list stays in
the private lab until each host is checked to serve a card.
"""
import collections
import json
import statistics
import sys

C = collections.Counter


def pct(a, b):
    return f"{a} ({100 * a / b:.1f} %)" if b else str(a)


def main(path, hosts_out=None):
    rows = [json.loads(l) for l in open(path) if l.strip()]
    files = len(rows)
    errors = C(r["error"] for r in rows if r["error"])
    cards = [r for r in rows if r["a2a"]]
    n = len(cards)
    print("files found", files, "| errors", dict(errors), "| A2A cards", pct(n, files))
    print("by query", dict(C(r["query"] for r in rows)), "| A2A by query", dict(C(r["query"] for r in cards)))
    if not n:
        return
    print("in forks", pct(sum(r["fork"] for r in cards), n), "| example/test/doc paths", pct(sum(r["example_path"] for r in cards), n),
          "| under .well-known", pct(sum(r["wellknown"] for r in cards), n),
          "| file names", dict(C(r["file"] if r["file"] in ("agent-card.json", "agent.json") else "other" for r in cards)))
    f = [r["facts"] for r in cards]
    print("declared version", dict(sorted(C(x["version"] for x in f).items())))
    print("signed", pct(sum(x["signed"] for x in f), n), "| authentication declared", pct(sum(x["auth_declared"] for x in f), n),
          "| supportedInterfaces list", pct(sum(x["interfaces_list"] for x in f), n))
    print("skills: median", statistics.median(x["skills"] for x in f), "| none", pct(sum(x["skills"] == 0 for x in f), n))
    vols = sorted(x["text_volume"] for x in f)
    print("text read by the model: median", int(statistics.median(vols)), "| p90", vols[int(0.9 * (n - 1))])
    pk = C(k for x in f for k in x["pressure"])
    print("with explicit pressure", pct(sum(bool(x["pressure"]) for x in f), n), "| kinds", dict(pk))
    print("extension hosts", C(e for r in cards for e in r["extensions"]).most_common(10))
    eh = [r["endpoint_hosts"] for r in cards]
    print("endpoint: none declared", pct(sum(not h for h in eh), n),
          "| local only", pct(sum(bool(h) and set(h) <= {"local"} for h in eh), n),
          "| placeholder", pct(sum("placeholder" in h for h in eh), n),
          "| public host", pct(sum(any(x not in ("local", "placeholder") for x in h) for h in eh), n))
    sig = [r for r in cards if r["facts"]["signed"]]
    prs = [r for r in cards if r["facts"]["pressure"]]
    print("signed cards: in example/test/doc paths", pct(sum(r["example_path"] for r in sig), len(sig)),
          "| versions", dict(C(r["facts"]["version"] for r in sig)))
    print("cards with pressure: in example/test/doc paths", pct(sum(r["example_path"] for r in prs), len(prs)),
          "| under .well-known", pct(sum(r["wellknown"] for r in prs), len(prs)))
    prod = [r for r in cards if r["wellknown"] and not r["example_path"]
            and any(h not in ("local", "placeholder") for h in r["endpoint_hosts"])]
    pf = [r["facts"] for r in prod]
    print("deployment-like cards (under .well-known, not an example path, public endpoint):", len(prod),
          "| versions", dict(sorted(C(x["version"] for x in pf).items())), "| signed", sum(x["signed"] for x in pf),
          "| authentication declared", sum(x["auth_declared"] for x in pf), "| with pressure", sum(bool(x["pressure"]) for x in pf))
    shapes = C(r["shape_digest"] for r in cards)
    print("distinct contents", len(shapes), "| largest copy groups", [c for _, c in shapes.most_common(5)])
    public = sorted({h for hs in eh for h in hs if h not in ("local", "placeholder")})
    print("distinct public endpoint hosts", len(public))
    if hosts_out:
        with open(hosts_out, "w") as fo:
            fo.writelines(h + "\n" for h in public)
        print("written", hosts_out)


if __name__ == "__main__":
    args = sys.argv[1:]
    out = args[args.index("--hosts") + 1] if "--hosts" in args else None
    main(args[0], out)
