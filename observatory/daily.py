"""Observatory daily archive: MCP registry, fixed panel of MCP servers, fixed panel of A2A cards.

Three measurements, all read-only:
  1. Official MCP registry: changes since the last pass (`updated_since` parameter),
     applied to a sorted local index (state/registry-index.tsv, one line per server).
  2. Fixed panel of open MCP servers: initialize + tools/list every day (no tool called),
     content stored once per version (content-addressed), change log.
  3. Fixed panel of domains publishing an A2A Agent Card: one GET of the public card per day
     (see observatory/a2a.py), same storage and change log under archive/a2a/.

Usage (from the repository root):
  python3 -I observatory/daily.py init-panel <probe_results.json>... [--size 1000]
  python3 -I observatory/daily.py registry-full     # (re)builds the full index (~3 min)
  python3 -I observatory/daily.py run [--date YYYY-MM-DD]

Outputs (versioned):
  observatory/state/registry-index.tsv       current registry index
  observatory/state/last-run.json            timestamp of the last pass
  observatory/panel.json                     fixed list of tracked servers and draw method
  observatory/archive/registry/YYYY-MM-DD.json   registry changes that day
  observatory/archive/panel/days/YYYY-MM-DD.json state of each panel server (digest or status)
  observatory/archive/panel/changes/YYYY-MM-DD.json  what changed since the previous pass
  observatory/archive/panel/blobs/xx/<sha256>.json.gz  content read by the model (instructions + tools), compressed
  observatory/archive/summary.jsonl          one line of indicators per day (for charts)

Blobs are text written by third parties: do not publish them without a decision (see docs/10).
"""
import collections
import concurrent.futures as cf
import datetime as dt
import gzip
import hashlib
import json
import os
import random
import re
import statistics
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "research"))
import probe_mcp_tools as P      # noqa: E402  (read-only probe)
import pressure_scope as R       # noqa: E402  (pressure rules, method 0.2.x)
import framing_cues as FC        # noqa: E402  (selection framings, rule set FC.METHOD)
sys.path.insert(0, HERE)
import a2a as A2A                # noqa: E402  (A2A card panel, step 3)

API = "https://registry.modelcontextprotocol.io/v0/servers"
META = "io.modelcontextprotocol.registry/official"
STATE = os.path.join(HERE, "state")
ARCH = os.path.join(HERE, "archive")
INDEX = os.path.join(STATE, "registry-index.tsv")
LAST = os.path.join(STATE, "last-run.json")
PANEL = os.path.join(HERE, "panel.json")


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def wjson(path, obj, compact=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, ensure_ascii=False, sort_keys=True, indent=None if compact else 1)
        f.write("\n")


# --- 1. Registry ----------------------------------------------------------------------------

def fetch_registry(updated_since=None):
    out, cursor, seen = [], None, set()
    while True:
        q = {"limit": "100"}
        if updated_since:
            q["updated_since"] = updated_since
        else:
            q["version"] = "latest"
        if cursor:
            q["cursor"] = cursor
        url = API + "?" + urllib.parse.urlencode(q)
        for attempt in range(5):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": P.UA})
                d = json.load(urllib.request.urlopen(req, timeout=60))
                break
            except Exception:
                if attempt == 4:
                    raise
                time.sleep(5 * (attempt + 1))
        out += d.get("servers") or []
        cursor = (d.get("metadata") or {}).get("nextCursor")
        if not cursor or cursor in seen:
            return out
        seen.add(cursor)


def row(entry):
    s, m = entry["server"], entry.get("_meta", {}).get(META, {})
    kinds = sorted({"remote"} if s.get("remotes") else set()) + sorted(
        {p.get("registryType", "?") for p in s.get("packages") or []})
    return {"name": s["name"], "version": s.get("version", ""), "status": m.get("status", "?"),
            "published": (m.get("publishedAt") or "")[:10], "kinds": ",".join(kinds),
            "latest": bool(m.get("isLatest", True))}


def read_index():
    idx = {}
    if os.path.exists(INDEX):
        for line in open(INDEX):
            if line.startswith("#") or not line.strip():
                continue
            name, version, status, published, kinds = line.rstrip("\n").split("\t")
            idx[name] = {"version": version, "status": status, "published": published, "kinds": kinds}
    return idx


def write_index(idx):
    os.makedirs(STATE, exist_ok=True)
    with open(INDEX, "w") as f:
        f.write("# name\tversion\tstatus\tfirst_or_latest_published\tkinds\n")
        for name in sorted(idx):
            v = idx[name]
            f.write("\t".join([name, v["version"], v["status"], v["published"], v["kinds"]]) + "\n")


def registry_full():
    idx = {}
    for e in fetch_registry():
        r = row(e)
        idx[r["name"]] = {k: r[k] for k in ("version", "status", "published", "kinds")}
    write_index(idx)
    return len(idx)


def registry_step(since):
    idx = read_index()
    before = len(idx)
    changes = {"new": [], "new_version": [], "status_change": []}
    for e in fetch_registry(updated_since=since):
        r = row(e)
        if not r["latest"]:
            continue
        old = idx.get(r["name"])
        new = {k: r[k] for k in ("version", "status", "published", "kinds")}
        if old is None:
            changes["new"].append(r["name"])
        elif old["version"] != new["version"]:
            changes["new_version"].append(r["name"])
        elif old["status"] != new["status"]:
            changes["status_change"].append([r["name"], old["status"], new["status"]])
        idx[r["name"]] = new
    write_index(idx)
    pub = {}
    for n in changes["new"]:
        p = n.split("/")[0]
        pub[p] = pub.get(p, 0) + 1
    status = {}
    for v in idx.values():
        status[v["status"]] = status.get(v["status"], 0) + 1
    return {
        "since": since, "servers_before": before, "servers_after": len(idx), "by_status": status,
        "counts": {k: len(v) for k, v in changes.items()},
        "top_new_publishers": sorted(pub.items(), key=lambda x: -x[1])[:15],
        **{k: sorted(v) for k, v in changes.items()},
    }


# --- 2. Panel -------------------------------------------------------------------------------

def init_panel(files, size):
    ok = set()
    for f in files:
        for r in json.load(open(f))["results"]:
            if r.get("status") == "ok" and r.get("tools"):
                ok.add(r["url"])
    urls = sorted(ok)
    random.Random(20261212).shuffle(urls)
    panel = {"created": now(), "size": min(size, len(urls)),
             "method": "random draw (seed 20261212) among the open remote MCP servers (tools/list without "
                       "authentication) of the random samples of the official registry of 2026-12-11 and 12; "
                       "one endpoint per host. Frozen list: servers that disappear stay in the panel (their "
                       "disappearance is a measurement).",
             "sources": [os.path.basename(f) for f in files],
             "urls": sorted(urls[:size])}
    wjson(PANEL, panel)
    return panel["size"]


def canonical(res):
    tools = sorted(res.get("tools") or [], key=lambda t: str(t.get("name")))
    return {"instructions": res.get("instructions"), "tools": tools,
            "serverInfo": res.get("serverInfo")}


def blob_path(h):
    return os.path.join(ARCH, "panel", "blobs", h[:2], h + ".json.gz")


def blob_store(content):
    raw = json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    h = hashlib.sha256(raw.encode()).hexdigest()
    path = blob_path(h)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # mtime=0: the same content always gives the same bytes (no false change in git)
        with gzip.GzipFile(path, "wb", mtime=0) as f:
            f.write(raw.encode())
    return h


def load_blob(h):
    with gzip.open(blob_path(h), "rt") as f:
        return json.load(f)


def text_volume(content):
    texts, _ = R.mcp_texts(content)
    return sum(len(t) for _, t in texts)


def pressure_kinds(content):
    texts, names = R.mcp_texts(content)
    items = [i for i in R.scan_texts(texts, names) if not i["quoted"]]
    return sorted({i["kind"] for i in items})


def framing_families(content):
    texts, _ = R.mcp_texts(content)
    fams = sorted({h[0] for h in FC.scan(texts)})
    return fams + (["any"] if fams else [])


def tool_diff(old, new):
    o = {t.get("name"): t for t in old.get("tools") or []}
    n = {t.get("name"): t for t in new.get("tools") or []}
    changed = sorted(k for k in set(o) & set(n)
                     if json.dumps(o[k], sort_keys=True) != json.dumps(n[k], sort_keys=True))
    return {"added": sorted(set(n) - set(o)), "removed": sorted(set(o) - set(n)), "changed": changed,
            "instructions_changed": (old.get("instructions") or "") != (new.get("instructions") or "")}


def _strip_digits(x):
    if isinstance(x, str):
        return re.sub(r"\d+", "#", x)
    if isinstance(x, list):
        return [_strip_digits(v) for v in x]
    if isinstance(x, dict):
        return {k: _strip_digits(v) for k, v in x.items()}
    return x


def change_kind(old, new):
    """substantive | numbers_only (only digits differ: counters, dates) | server_info_only (only serverInfo)."""
    pick = lambda c: {"instructions": c.get("instructions"), "tools": c.get("tools")}
    a, b = pick(old), pick(new)
    if a == b:
        return "server_info_only"
    if _strip_digits(a) == _strip_digits(b):
        return "numbers_only"
    return "substantive"


def _unordered(x):
    """JSON Schema lists whose order has no meaning, sorted: reordering them is not a change."""
    if isinstance(x, dict):
        return {k: sorted(v, key=str) if k in ("required", "enum", "type") and isinstance(v, list) else _unordered(v)
                for k, v in x.items()}
    return [_unordered(v) for v in x] if isinstance(x, list) else x


def change_scope(old, new):
    """(text_changed, definition_changed), digits set aside.
    text: what mcp_texts() returns (instructions, descriptions of tools and of top-level parameters).
    definition: anything else in the tools (names, schemas, annotations, nested descriptions…)."""
    texts = lambda c: sorted(json.dumps(_strip_digits(t)) for _, t in R.mcp_texts(c)[0])

    def rest(c):
        tools = _strip_digits(_unordered(json.loads(json.dumps(c.get("tools") or []))))
        for t in tools:
            t.pop("description", None)
            for p in ((t.get("inputSchema") or {}).get("properties") or {}).values():
                if isinstance(p, dict) and isinstance(p.get("description"), str):
                    del p["description"]
        return sorted(json.dumps(t, sort_keys=True) for t in tools)
    return texts(old) != texts(new), rest(old) != rest(new)


def previous_day(day):
    d = os.path.join(ARCH, "panel", "days")
    if not os.path.isdir(d):
        return None
    days = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json") and f[:-5] < day)
    return days[-1] if days else None


def auto_optout(day, state, streak=3):
    """A host answering HTTP 403 on `streak` consecutive passes is added to optout.txt (see PROBING.md)."""
    d = os.path.join(ARCH, "panel", "days")
    days = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json") and f[:-5] <= day)[-streak:]
    if len(days) < streak:
        return []
    past = [json.load(open(os.path.join(d, x + ".json"))) for x in days[:-1]] + [state]
    added = []
    for url in state:
        if all(p.get(url) == "!http_403" for p in past):
            added.append((urllib.parse.urlparse(url).hostname or "").lower())
    known = P.optout_hosts()
    added = sorted(h for h in set(added) if h and h not in known)
    if added:
        with open(P.OPTOUT_FILE, "a") as f:
            for h in added:
                f.write(f"{h}  # auto: HTTP 403 on {streak} consecutive passes up to {day}\n")
    return added


def panel_step(day):
    panel = json.load(open(PANEL))
    oo = P.optout_hosts()
    urls = [u for u in panel["urls"] if not P.opted_out(u, oo)]
    with cf.ThreadPoolExecutor(8) as ex:
        results = list(ex.map(P.probe, urls))
    state = {u: "!opted_out" for u in panel["urls"] if P.opted_out(u, oo)}
    for r in results:
        state[r["url"]] = blob_store(canonical(r)) if r["status"] == "ok" else "!" + r["status"]
    wjson(os.path.join(ARCH, "panel", "days", day + ".json"), state)
    auto_optout(day, state)

    prev_day = previous_day(day)
    prev = json.load(open(os.path.join(ARCH, "panel", "days", prev_day + ".json"))) if prev_day else {}
    changes, vols, framing = [], [], collections.Counter()
    for url, h in sorted(state.items()):
        if not h.startswith("!"):
            content = load_blob(h)
            vols.append(text_volume(content))
            framing.update(framing_families(content))
        p = prev.get(url)
        if p is None or p == h:
            continue
        entry = {"url": url, "before": p, "after": h}
        if not p.startswith("!") and not h.startswith("!"):
            a, b = load_blob(p), load_blob(h)
            entry["diff"] = tool_diff(a, b)
            entry["kind"] = change_kind(a, b)
            entry["text_changed"], entry["definition_changed"] = change_scope(a, b)
            entry["volume_delta"] = text_volume(b) - text_volume(a)
            pa, pb = pressure_kinds(a), pressure_kinds(b)
            entry["pressure_added"] = sorted(set(pb) - set(pa))
            entry["pressure_removed"] = sorted(set(pa) - set(pb))
        changes.append(entry)
    ok = sum(not h.startswith("!") for h in state.values())
    opted = sum(h == "!opted_out" for h in state.values())
    kinds = P.optout_kinds()
    content_changes = [c for c in changes if "diff" in c]
    summary = {
        "previous_day": prev_day, "panel_size": len(state), "ok": ok,
        "unavailable": len(state) - ok - opted, "opted_out": opted,
        "opted_out_auto_403": sum(h == "!opted_out" and P.excluded_kind(u, kinds) == "auto_403" for u, h in state.items()),
        "content_changed": len(content_changes),
        "content_changed_substantive": sum(c["kind"] == "substantive" for c in content_changes),
        # of the substantive changes: those that touch the text the model reads; the others only touch schemas, names…
        "text_changed": sum(c["kind"] == "substantive" and c["text_changed"] for c in content_changes),
        "definition_only_changed": sum(c["kind"] == "substantive" and not c["text_changed"] for c in content_changes),
        "content_changed_numbers_only": sum(c["kind"] == "numbers_only" for c in content_changes),
        "content_changed_server_info_only": sum(c["kind"] == "server_info_only" for c in content_changes),
        "went_down": sum(1 for c in changes if c["after"].startswith("!") and c["after"] != "!opted_out"
                         and not c["before"].startswith("!")),
        "came_back": sum(1 for c in changes if c["before"].startswith("!") and not c["after"].startswith("!")),
        "tools_added": sum(len(c["diff"]["added"]) for c in content_changes),
        "tools_removed": sum(len(c["diff"]["removed"]) for c in content_changes),
        "tools_changed": sum(len(c["diff"]["changed"]) for c in content_changes),
        "servers_gaining_pressure": sum(1 for c in content_changes if c["pressure_added"]),
        "text_volume_median": int(statistics.median(vols)) if vols else None,
        # servers whose text uses a selection framing studied in the lab literature
        "framing": {f: framing[f] for f in FC.FAMILIES + ["any"]},
        "framing_method": FC.METHOD,
    }
    wjson(os.path.join(ARCH, "panel", "changes", day + ".json"), {"summary": summary, "changes": changes})
    return summary


# --- Daily pass --------------------------------------------------------------------------

def run(day):
    started = now()
    last = json.load(open(LAST)) if os.path.exists(LAST) else {}
    if not os.path.exists(INDEX):
        n = registry_full()
        reg = {"since": None, "full_rebuild": True, "servers_after": n}
    else:
        reg = registry_step(last.get("registry_since") or (day + "T00:00:00Z"))
    wjson(os.path.join(ARCH, "registry", day + ".json"), reg)
    pan = panel_step(day) if os.path.exists(PANEL) else None
    a2a = None
    if os.path.exists(A2A.PANEL):
        try:
            a2a = A2A.step(day, ARCH)
        except Exception as e:  # the A2A panel must never block the MCP pass
            a2a = {"error": f"{type(e).__name__}: {e}"[:300]}
    line = {"day": day, "run_started": started, "run_finished": now(),
            "registry": {k: reg.get(k) for k in ("servers_after", "counts", "by_status")},
            "panel": pan, "a2a": a2a}
    os.makedirs(ARCH, exist_ok=True)
    # One line per day: a second pass on the same day replaces that day's line.
    path = os.path.join(ARCH, "summary.jsonl")
    kept = []
    if os.path.exists(path):
        with open(path) as f:
            kept = [l for l in f if l.strip() and json.loads(l).get("day") != day]
    kept.append(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
    with open(path + ".tmp", "w") as f:
        f.writelines(kept)
    os.replace(path + ".tmp", path)
    wjson(LAST, {"registry_since": started, "last_day": day})
    return line


def main(argv):
    if not argv:
        sys.exit(__doc__)
    cmd = argv[0]
    if cmd == "init-panel":
        size = 1000
        files = [a for a in argv[1:] if not a.startswith("--")]
        if "--size" in argv:
            size = int(argv[argv.index("--size") + 1]); files.remove(str(size))
        print(init_panel(files, size), "servers in the panel")
    elif cmd == "registry-full":
        print(registry_full(), "servers in the index")
    elif cmd == "run":
        day = argv[argv.index("--date") + 1] if "--date" in argv else dt.date.today().isoformat()
        print(json.dumps(run(day), ensure_ascii=False, indent=1))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
