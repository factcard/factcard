#!/usr/bin/env python3
"""Collects A2A Agent Cards published in public GitHub repositories.
Run ON YOUR OWN MACHINE, with the GitHub CLI (`gh`) logged in to your account:
    gh auth status
    python3 research/collect_a2a_cards.py --out a2a-cards.jsonl
What the script does:
  1. searches, through the code search API, for agent-card.json and agent.json files;
  2. downloads each file found (read-only, public repositories);
  3. keeps ONLY facts about the card: declared version, signatures, declared authentication,
     number of skills, text volume, pressure kinds (method 0.2.x), extension URIs, and the host
     names of the endpoints the card declares (public hosts only; local addresses become "local");
  4. writes one JSON line per file to --out.
What it NEVER writes: the repository name or the file path (replaced by a digest), the card text,
names, e-mail addresses, URL paths or parameters.
GitHub limits: code search is rate-limited (about 10 requests / minute) and returns at most
1,000 results per query; the script splits by file size and waits between requests.
Expect 20 to 60 minutes. Safe to interrupt: re-running the same command resumes.
Useful options:
    --max-files 50       for a quick trial
    --queries card       for a single query (see QUERIES)
Then, in the lab: python3 -I research/analyze_a2a_cards.py a2a-cards.jsonl
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "observatory"))
from collect_mcp_configs import EXAMPLE_HINT, SEARCH_PAUSE, SIZE_SLICES, fetch_file, parse_jsonc, search  # noqa: E402
import a2a as A2A                # noqa: E402  (same facts as the daily A2A panel)

# Code search needs a content term besides the file name.
QUERIES = {
    "card": "filename:agent-card.json name",
    "wellknown_agent": "path:.well-known filename:agent.json name",
    "agent_json_a2a": "filename:agent.json protocolVersion",
    "agent_json_skills": "filename:agent.json skills capabilities",
}
LOCAL = re.compile(r"^(localhost|127\.\d+\.\d+\.\d+|0\.0\.0\.0|\[?::1\]?|host\.docker\.internal)$|\.local$|\.internal$", re.I)
PRIVATE_IP = re.compile(r"^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)")


def host_of(u):
    try:
        h = (urllib.parse.urlsplit(str(u)).hostname or "").lower()
    except Exception:
        return None
    if not h:
        return None
    if LOCAL.search(h) or PRIVATE_IP.match(h):
        return "local"
    if "{" in str(u) or "$" in str(u) or h in ("example.com", "example.org") or h.endswith((".example.com", ".example")):
        return "placeholder"
    return h


def endpoint_hosts(card):
    urls = [card.get("url")]
    for key in ("supportedInterfaces", "additionalInterfaces", "interfaces"):
        for i in card.get(key) or []:
            if isinstance(i, dict):
                urls.append(i.get("url"))
    return sorted({h for h in (host_of(u) for u in urls if isinstance(u, str)) if h})


def looks_a2a(card):
    """A card has a name and at least one A2A-specific field (many tools use agent.json for other formats)."""
    return isinstance(card, dict) and isinstance(card.get("name"), str) and any(
        k in card for k in ("skills", "capabilities", "protocolVersion", "supportedInterfaces",
                            "defaultInputModes", "preferredTransport"))


def extension_uris(card):
    cap = card.get("capabilities")
    exts = cap.get("extensions") if isinstance(cap, dict) else None
    out = set()
    for e in exts or []:
        if isinstance(e, dict) and isinstance(e.get("uri"), str):
            p = urllib.parse.urlsplit(e["uri"])
            out.add((p.hostname or e["uri"])[:80])
    return sorted(out)


def record(fid, qname, item, text):
    path = item.get("path") or ""
    rec = {"id": fid, "query": qname, "fork": bool(item["repository"].get("fork")),
           "example_path": bool(EXAMPLE_HINT.search(path)), "wellknown": "/.well-known/" in "/" + path,
           "file": os.path.basename(path), "error": None, "a2a": False}
    if text is None:
        rec["error"] = "fetch"
        return rec
    try:
        card = parse_jsonc(text)
    except Exception:
        rec["error"] = "parse"
        return rec
    if not looks_a2a(card):
        return rec
    canon = {k: v for k, v in card.items() if k not in ("url", "provider", "supportedInterfaces", "documentationUrl", "iconUrl")}
    rec.update({
        "a2a": True,
        "facts": A2A.facts(card),
        "extensions": extension_uris(card),
        "endpoint_hosts": endpoint_hosts(card),
        # same content (apart from URLs and provider) = same digest: finds templates copied many times
        "shape_digest": hashlib.sha256(json.dumps(canon, sort_keys=True).encode()).hexdigest()[:16],
    })
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--queries", default=",".join(QUERIES))
    ap.add_argument("--max-files", type=int, default=0)
    a = ap.parse_args()

    done = set()
    if os.path.exists(a.out):
        for l in open(a.out):
            try:
                done.add(json.loads(l)["id"])
            except Exception:
                pass
    fout = open(a.out, "a")
    n_new = 0
    for qname in a.queries.split(","):
        query = QUERIES[qname]
        for sl in SIZE_SLICES:
            for page in range(1, 11):
                time.sleep(SEARCH_PAUSE)
                res = search(f"{query} size:{sl}", page)
                items = (res or {}).get("items") or []
                total = (res or {}).get("total_count", 0)
                print(f"[{qname} size:{sl} p{page}] {len(items)} / {total}", file=sys.stderr)
                for it in items:
                    repo = it["repository"]["full_name"]; path = it["path"]
                    fid = hashlib.sha256(f"{repo}/{path}".encode()).hexdigest()[:16]
                    if fid in done:
                        continue
                    done.add(fid)
                    ref = (it.get("url") or "").split("ref=")[-1] or "HEAD"
                    rec = record(fid, qname, it, fetch_file(repo, path, ref))
                    fout.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n"); fout.flush()
                    n_new += 1
                    if a.max_files and n_new >= a.max_files:
                        print(f"stopping: {n_new} files", file=sys.stderr); return
                if len(items) < 100 or page * 100 >= min(total, 1000):
                    break
    print(f"done: {n_new} new files in {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
