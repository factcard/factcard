"""Builds the public change feed of the Factcard observatory from the daily indicators.

Usage: python3 -I observatory/feed.py <summary.jsonl> <out_dir>

Writes <out_dir>/feed.xml (Atom) and <out_dir>/feed.json (JSON Feed 1.1): one entry per
archived day, newest first, last 90 days. Counts only: no server, host or publisher is
named, and no archived third-party text is quoted. Everything comes from summary.jsonl,
so the feed can be rebuilt by anyone from the public data.
"""
import json
import os
import sys
from xml.sax.saxutils import escape

SITE = "https://factcard.dev"
MAX_ENTRIES = 90
LIST_NAMES = {"github-2026-12": "A2A, hosts found through GitHub (Dec 2026)"}


def n(x):
    return "–" if x is None else f"{x:,}"


def delta(a, b):
    if a is None or b is None:
        return None
    return a - b


def probed(p):
    """Hosts actually contacted: an excluded host is never counted as not answering (PROBING.md)."""
    return None if p.get("panel_size") is None else p["panel_size"] - (p.get("opted_out") or 0)


def excluded(p):
    k, auto = p.get("opted_out") or 0, p.get("opted_out_auto_403") or 0
    parts = ([f"{n(auto)} excluded after repeated 403 responses"] if auto else []) + ([f"{n(k - auto)} opted out"] if k > auto else [])
    return f" ({', '.join(parts)})" if parts else ""


def sgn(x):
    return "–" if x is None else (f"+{x:,}" if x >= 0 else f"−{abs(x):,}")


def a2a_lines(label, cur, prev, notable):
    if not cur or cur.get("ok") is None:
        return []
    lines = [f"{label}: {n(cur['ok'])} / {n(probed(cur))} cards served{excluded(cur)}"]
    if cur.get("content_changed") is not None and (cur.get("previous_day") or prev):
        lines.append(f"  card content changed: {n(cur.get('content_changed_substantive'))} substantive, "
                     f"{n(cur.get('content_changed_numbers_only'))} numbers only")
    lines.append(f"  went down {n(cur.get('went_down'))}, came back {n(cur.get('came_back'))}, "
                 f"declared version changed {n(cur.get('version_changed'))}")
    if cur.get("framing"):
        lines.append(f"  selection framing (rule set {cur.get('framing_method', '0.1')}): {n(cur['framing'].get('any'))} cards")
    sig = f"  signed {n(cur.get('signed'))}"
    if cur.get("signed_valid") is not None:
        sig += f", of which {n(cur['signed_valid'])} verify"
    lines.append(sig)
    if prev and prev.get("ok") is not None:
        for key, what in (("signed", "signed cards"), ("signed_valid", "valid signatures")):
            d = delta(cur.get(key), prev.get(key))
            if d:
                notable.append(f"{label}: {what} {sgn(d)} ({n(prev.get(key))} → {n(cur.get(key))})")
    if cur.get("cards_gaining_pressure"):
        notable.append(f"{label}: {n(cur['cards_gaining_pressure'])} card(s) gained explicit pressure on the model")
    if cur.get("version_changed"):
        notable.append(f"{label}: {n(cur['version_changed'])} card(s) changed their declared A2A version")
    return lines


def entry(row, prev):
    day, notable, lines = row["day"], [], []
    reg, pprev = row.get("registry") or {}, (prev or {}).get("registry") or {}
    if reg.get("servers_after") is not None:
        net = delta(reg.get("servers_after"), pprev.get("servers_after"))
        c = reg.get("counts") or {}
        lines.append(f"MCP registry: {n(reg['servers_after'])} servers ({sgn(net)} since {prev['day'] if prev else 'the previous pass'}); "
                     f"since the previous pass: {n(c.get('new'))} new, {n(c.get('new_version'))} new versions, {n(c.get('status_change'))} status changes")
    p = row.get("panel") or {}
    if p.get("ok") is not None:
        lines.append(f"MCP panel: {n(p['ok'])} / {n(probed(p))} servers answered{excluded(p)}")
        lines.append(f"  tool definitions changed on {n(p.get('content_changed_substantive'))} servers"
                     + (f", of which {n(p['text_changed'])} in the text the model reads" if p.get("text_changed") is not None else "")
                     + (f"; {n(p.get('content_changed_numbers_only'))} more changed only digits, "
                        f"{n(p.get('content_changed_server_info_only'))} only the version they announce"
                        if p.get("content_changed_numbers_only") is not None else ""))
        lines.append(f"  tools added {n(p.get('tools_added'))}, removed {n(p.get('tools_removed'))}, modified {n(p.get('tools_changed'))}")
        lines.append(f"  went down {n(p.get('went_down'))}, came back {n(p.get('came_back'))}; "
                     f"median text read {n(p.get('text_volume_median'))} characters")
        fr = p.get("framing")
        if fr:
            lines.append(f"  selection framing (rule set {p.get('framing_method', '0.1')}): {n(fr.get('any'))} servers "
                         f"(priority {n(fr.get('priority'))}, promotion {n(fr.get('promotion'))}, "
                         f"superlative {n(fr.get('superlative'))}, endorsement {n(fr.get('endorsement'))}, "
                         f"comparative {n(fr.get('comparative'))})")
            d = delta(fr.get("any"), ((prev or {}).get("panel") or {}).get("framing", {}).get("any"))
            if d and abs(d) >= 3:
                notable.append(f"MCP panel: servers using a selection framing {sgn(d)}")
        if p.get("servers_gaining_pressure"):
            notable.append(f"MCP panel: {n(p['servers_gaining_pressure'])} server(s) gained explicit pressure on the model")
        if p.get("ok") and p.get("content_changed_substantive") is not None:
            share = 100 * p["content_changed_substantive"] / p["ok"]
            if share >= 10:
                notable.append(f"MCP panel: unusually high change rate, {share:.1f} % of servers changed substantively")
    a = row.get("a2a") or {}
    pa = (prev or {}).get("a2a") or {}
    if a.get("error"):
        lines.append("A2A: pass failed, no figures today")
    else:
        lines += a2a_lines("A2A, SECCARD domains", a, pa, notable)
        for lid, cur in sorted((a.get("lists") or {}).items()):
            lines += a2a_lines(LIST_NAMES.get(lid, f"A2A, list {lid}"), cur, (pa.get("lists") or {}).get(lid), notable)
        if a.get("signature_check") == "unavailable":
            lines.append("A2A: signatures not verified today")
    subst = p.get("content_changed_substantive")
    title = f"Pass of {day}: " + (f"{n(subst)} MCP servers changed their tool definitions" if subst is not None
                                  else "first pass" if prev is None else "no panel figures")
    if notable:
        title += f"; {len(notable)} notable change{'s' if len(notable) > 1 else ''}"
    body = (["Notable:"] + [f"- {x}" for x in notable] + [""] if notable else []) + lines
    body += ["", f"Data: {SITE}/observatory/archive/summary.jsonl (CC BY 4.0). Counts only; no server or publisher is named."]
    started = row.get("run_finished") or f"{day}T00:00:00Z"
    return {"id": f"{SITE}/#pass-{day}", "url": f"{SITE}/#pass-{day}", "title": title,
            "content_text": "\n".join(body), "date_published": started, "tags": ["notable"] if notable else []}


def build(rows):
    rows = sorted(rows, key=lambda r: r["day"])
    out = [entry(r, rows[i - 1] if i else None) for i, r in enumerate(rows)]
    return list(reversed(out))[:MAX_ENTRIES]


def write(entries, out):
    os.makedirs(out, exist_ok=True)
    jf = {"version": "https://jsonfeed.org/version/1.1", "title": "Factcard observatory: daily changes",
          "home_page_url": SITE + "/", "feed_url": SITE + "/feed.json", "language": "en",
          "description": "What changed yesterday in the text AI models read from MCP servers and A2A Agent Cards. Counts only.",
          "authors": [{"name": "The Factcard authors", "url": SITE + "/"}], "items": entries}
    with open(os.path.join(out, "feed.json"), "w") as f:
        json.dump(jf, f, ensure_ascii=False, indent=1)
        f.write("\n")
    updated = entries[0]["date_published"] if entries else "1970-01-01T00:00:00Z"
    x = ['<?xml version="1.0" encoding="utf-8"?>', '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en">',
         "<title>Factcard observatory: daily changes</title>", f'<link href="{SITE}/"/>',
         f'<link rel="self" href="{SITE}/feed.xml"/>', f"<id>{SITE}/feed.xml</id>", f"<updated>{updated}</updated>",
         "<author><name>The Factcard authors</name></author>"]
    for e in entries:
        x += ["<entry>", f"<title>{escape(e['title'])}</title>", f'<link href="{e["url"]}"/>', f"<id>{e['id']}</id>",
              f"<updated>{e['date_published']}</updated>", f'<content type="text">{escape(e["content_text"])}</content>', "</entry>"]
    x.append("</feed>")
    with open(os.path.join(out, "feed.xml"), "w") as f:
        f.write("\n".join(x) + "\n")


def main(summary, out):
    with open(summary) as f:
        rows = [json.loads(l) for l in f if l.strip()]
    entries = build(rows)
    write(entries, out)
    return len(entries)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print(f"{main(sys.argv[1], sys.argv[2])} entries written to {sys.argv[2]}")
