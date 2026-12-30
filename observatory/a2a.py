"""Daily A2A panel: fixed list of domains that published a public Agent Card.

Read-only: one HTTPS GET of the public card at /.well-known/agent-card.json, and only if that
fails, /.well-known/agent.json (path used by A2A 0.x). Nothing else is requested; the agent itself
is never called. Same opt-out list as the MCP probe (observatory/optout.txt).

Called by observatory/daily.py (step 3). Standalone:
  python3 -I observatory/a2a.py init-panel docs/data/raw/2026-12-dns-adoption.json
  python3 -I observatory/a2a.py add-list <id> <YYYY-MM-DD> "<method>" <domains.json>
  python3 -I observatory/a2a.py run [--date YYYY-MM-DD] [--arch DIR]

Outputs:
  observatory/a2a_panel.json                          fixed list of domains and draw method (public)
  observatory/a2a_lists/<id>.json                     domains of the lists added later (private; the panel
                                                      file keeps their id, date, method and size)
  observatory/archive/a2a/days/YYYY-MM-DD.json        state of each domain (digest or status) (private)
  observatory/archive/a2a/changes/YYYY-MM-DD.json     what changed since the previous pass (private)
  observatory/archive/a2a/blobs/xx/<sha256>.json.gz   card as served, compressed (private: third-party text)
The day's indicators go into observatory/archive/summary.jsonl under "a2a".
"""
import collections
import concurrent.futures as cf
import datetime as dt
import gzip
import hashlib
import json
import os
import re
import statistics
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "research"))
import probe_mcp_tools as P      # noqa: E402  (opt-out list)
import pressure_scope as R       # noqa: E402  (pressure rules, method 0.2.x)
import framing_cues as FC        # noqa: E402  (selection framings, rule set FC.METHOD)

UA = "factcard-research/0.1 (read-only fetch of public agent cards; +https://factcard.dev/probing)"
PANEL = os.path.join(HERE, "a2a_panel.json")
LISTS = os.path.join(HERE, "a2a_lists")   # domains of the lists added later (private)
PATHS = ("/.well-known/agent-card.json", "/.well-known/agent.json")
MAX_BYTES = 2_000_000
TIMEOUT = 15


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def wjson(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, ensure_ascii=False, sort_keys=True, indent=1)
        f.write("\n")


# --- Panel ----------------------------------------------------------------------------------

def init_panel(dns_file):
    domains = sorted({r["domain"].lower() for r in json.load(open(dns_file))["results"]})
    wjson(PANEL, {
        "created": now(), "size": len(domains),
        "method": "every domain of the SECCARD 'in the wild' corpus (arXiv 2611.18887, "
                  "https://github.com/cps-sec/seccard, CC BY 4.0): domains that served a valid A2A Agent "
                  "Card at /.well-known in a crawl of 36.1 M domains (Common Crawl CC-MAIN-2026-12). "
                  "Frozen list: domains that stop serving a card stay in the panel (their disappearance "
                  "is a measurement). New sources are added as separate, dated lists.",
        "domains": domains})
    return len(domains)


# --- Fetch ----------------------------------------------------------------------------------

def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        body = r.read(MAX_BYTES + 1)
        return r.status, body


def fetch(domain):
    """Returns {"domain", "status", "path"?, "card"?}. status: ok, not_found, http_<code>, too_large,
    not_json, not_card, unreachable."""
    last = "unreachable"
    for path in PATHS:
        try:
            code, body = _get("https://" + domain + path)
        except urllib.error.HTTPError as e:
            last = "not_found" if e.code in (404, 410) else f"http_{e.code}"
            if e.code in (404, 410):
                continue
            return {"domain": domain, "status": last}
        except Exception:
            return {"domain": domain, "status": "unreachable"}
        if len(body) > MAX_BYTES:
            return {"domain": domain, "status": "too_large"}
        try:
            card = json.loads(body.decode("utf-8-sig"))
        except Exception:
            last = "not_json"
            continue
        if not isinstance(card, dict) or not isinstance(card.get("name"), str):
            last = "not_card"
            continue
        return {"domain": domain, "status": "ok", "path": path, "card": card}
    return {"domain": domain, "status": last}


# --- Storage and facts ----------------------------------------------------------------------

def blob_path(arch, h):
    return os.path.join(arch, "a2a", "blobs", h[:2], h + ".json.gz")


def blob_store(arch, content):
    raw = json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    h = hashlib.sha256(raw.encode()).hexdigest()
    path = blob_path(arch, h)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with gzip.GzipFile(path, "wb", mtime=0) as f:
            f.write(raw.encode())
    return h


def load_blob(arch, h):
    with gzip.open(blob_path(arch, h), "rt") as f:
        return json.load(f)


def version(card):
    """Declared A2A protocol version, as major.minor: root protocolVersion (0.2, 0.3), else the
    first supportedInterfaces[].protocolVersion (1.0); 'undeclared' if neither."""
    v = card.get("protocolVersion")
    if not isinstance(v, str):
        for i in card.get("supportedInterfaces") or []:
            if isinstance(i, dict) and isinstance(i.get("protocolVersion"), str):
                v = i["protocolVersion"]
                break
    m = re.match(r"\s*v?(\d+)\.(\d+)", v) if isinstance(v, str) else None
    return f"{m.group(1)}.{m.group(2)}" if m else "undeclared"


def facts(card):
    texts, names = R.a2a_texts(card)
    items = [i for i in R.scan_texts(texts, names) if not i["quoted"]]
    sigs = card.get("signatures")
    return {
        "version": version(card),
        "signed": isinstance(sigs, list) and len(sigs) > 0,
        "auth_declared": bool(card.get("securitySchemes")),
        "interfaces_list": isinstance(card.get("supportedInterfaces"), list),
        "skills": len(card.get("skills") or []) if isinstance(card.get("skills"), list) else 0,
        "text_volume": sum(len(t) for _, t in texts),
        "pressure": sorted({i["kind"] for i in items}),
        "framing": sorted({h[0] for h in FC.scan(texts)}),
    }


HEXID = re.compile(r"[0-9a-fA-F]{8,}")


def _strip_digits(x):
    """Masks digits and generated identifiers (runs of 8+ hex characters, e.g. per-request refs)."""
    if isinstance(x, str):
        return re.sub(r"\d+", "#", HEXID.sub("#", x))
    if isinstance(x, list):
        return [_strip_digits(v) for v in x]
    if isinstance(x, dict):
        return {k: _strip_digits(v) for k, v in x.items()}
    return x


def change_kind(old, new):
    """substantive | numbers_only (only digits or generated identifiers differ: versions, counters,
    dates, per-request references)."""
    return "numbers_only" if _strip_digits(old) == _strip_digits(new) else "substantive"


def previous_day(arch, day):
    d = os.path.join(arch, "a2a", "days")
    if not os.path.isdir(d):
        return None
    days = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json") and f[:-5] < day)
    return days[-1] if days else None


def auto_optout(arch, day, state, streak=3):
    """A domain answering HTTP 403 on `streak` consecutive passes is added to optout.txt, as for the
    MCP probe (see PROBING.md)."""
    d = os.path.join(arch, "a2a", "days")
    days = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json") and f[:-5] <= day)[-streak:]
    if len(days) < streak:
        return []
    past = [json.load(open(os.path.join(d, x + ".json"))) for x in days[:-1]] + [state]
    known = P.optout_hosts()
    added = sorted(dom for dom in state if all(p.get(dom) == "!http_403" for p in past) and dom not in known)
    if added:
        with open(P.OPTOUT_FILE, "a") as f:
            for dom in added:
                f.write(f"{dom}  # auto (A2A card): HTTP 403 on {streak} consecutive passes up to {day}\n")
    return added


def panel_lists(panel):
    """[(id, domains)]: the original list first (SECCARD), then the dated lists added later."""
    out = [("seccard", panel["domains"])]
    for x in panel.get("extra_lists", []):
        path = os.path.join(LISTS, x["id"] + ".json")
        if os.path.exists(path):  # absent from the public export: these lists stay private
            out.append((x["id"], json.load(open(path))["domains"]))
    return out


def verify_signatures(arch, state, per):
    """Adds per[d]["signature"] for signed cards (see research/verify_a2a_signatures.py). Needs the
    `cryptography` package; without it the check is skipped and reported as "unavailable"."""
    try:
        import verify_a2a_signatures as V
    except Exception:
        return "unavailable"
    signed = [d for d, f in per.items() if f["signed"]]

    def one(d):
        try:
            return d, V.verify_card(load_blob(arch, state[d]), d)
        except Exception:
            return d, "error"
    with cf.ThreadPoolExecutor(8) as ex:
        for d, outcome in ex.map(one, signed):
            per[d]["signature"] = outcome
    return "ok"


def summarize(state, per, changes, paths):
    per = {d: f for d, f in per.items() if d in state}
    changes = [c for c in changes if c["domain"] in state]
    ok = len(per)
    opted = sum(h == "!opted_out" for h in state.values())
    kinds = P.optout_kinds()
    content = [c for c in changes if "kind" in c]
    statuses = collections.Counter(h[1:] for h in state.values() if h.startswith("!") and h != "!opted_out")
    return {
        "panel_size": len(state), "ok": ok,
        "unavailable": len(state) - ok - opted, "opted_out": opted,
        "opted_out_auto_403": sum(h == "!opted_out" and P.excluded_kind("https://" + d + "/", kinds) == "auto_403"
                                  for d, h in state.items()),
        "unavailable_by_status": dict(sorted(statuses.items())),
        "served_at_legacy_path": sum(1 for d in state if paths.get(d) == "/.well-known/agent.json"),
        "versions": dict(sorted(collections.Counter(f["version"] for f in per.values()).items())),
        "signed": sum(f["signed"] for f in per.values()),
        # outcome of the signature check: valid | invalid | key_not_found | unsupported | malformed
        "signed_valid": sum(f.get("signature") == "valid" for f in per.values()),
        "signature_outcomes": dict(sorted(collections.Counter(f["signature"] for f in per.values()
                                                              if f.get("signature")).items())),
        "auth_declared": sum(f["auth_declared"] for f in per.values()),
        "with_supported_interfaces": sum(f["interfaces_list"] for f in per.values()),
        "with_pressure": sum(bool(f["pressure"]) for f in per.values()),
        # cards whose text uses a selection framing studied in the lab literature
        "framing": {fam: sum(fam in f.get("framing", []) for f in per.values()) for fam in FC.FAMILIES}
        | {"any": sum(bool(f.get("framing")) for f in per.values())},
        "framing_method": FC.METHOD,
        "text_volume_median": int(statistics.median(f["text_volume"] for f in per.values())) if per else None,
        "content_changed": len(content),
        "content_changed_substantive": sum(c["kind"] == "substantive" for c in content),
        "content_changed_numbers_only": sum(c["kind"] == "numbers_only" for c in content),
        "version_changed": sum(1 for c in content if c["version"]),
        "went_down": sum(1 for c in changes if c["after"].startswith("!") and c["after"] != "!opted_out"
                         and not c["before"].startswith("!")),
        "came_back": sum(1 for c in changes if c["before"].startswith("!") and not c["after"].startswith("!")),
        "cards_gaining_pressure": sum(1 for c in content if c["pressure_added"]),
    }


def add_list(list_id, added, method, domains_file):
    """Adds a dated list of domains to the panel (domains already tracked are skipped)."""
    panel = json.load(open(PANEL))
    known = {d for _, doms in panel_lists(panel) for d in doms}
    if any(x["id"] == list_id for x in panel.get("extra_lists", [])):
        sys.exit(f"list {list_id} already exists")
    doms = sorted({d.strip().lower() for d in json.load(open(domains_file))} - known)
    wjson(os.path.join(LISTS, list_id + ".json"), {"id": list_id, "added": added, "domains": doms})
    panel.setdefault("extra_lists", []).append({"id": list_id, "added": added, "method": method, "size": len(doms)})
    wjson(PANEL, panel)
    return len(doms)


# --- Daily step -----------------------------------------------------------------------------

def step(day, arch, auto_opt_out=True):
    panel = json.load(open(PANEL))
    lists = panel_lists(panel)
    every = sorted({d for _, doms in lists for d in doms})
    oo = P.optout_hosts()
    live = [d for d in every if not P.opted_out("https://" + d + "/", oo)]
    with cf.ThreadPoolExecutor(16) as ex:
        results = list(ex.map(fetch, live))
    state = {d: "!opted_out" for d in every if d not in live}
    paths = {}
    for r in results:
        if r["status"] == "ok":
            state[r["domain"]] = blob_store(arch, r["card"])
            paths[r["domain"]] = r["path"]
        else:
            state[r["domain"]] = "!" + r["status"]
    wjson(os.path.join(arch, "a2a", "days", day + ".json"), state)
    if auto_opt_out:  # never from a trial run in a scratch archive
        auto_optout(arch, day, state)

    prev_day = previous_day(arch, day)
    prev = json.load(open(os.path.join(arch, "a2a", "days", prev_day + ".json"))) if prev_day else {}
    per = {d: facts(load_blob(arch, h)) for d, h in state.items() if not h.startswith("!")}
    sig_check = verify_signatures(arch, state, per)
    changes = []
    for d, h in sorted(state.items()):
        p = prev.get(d)
        if p is None or p == h:
            continue
        entry = {"domain": d, "before": p, "after": h}
        if not p.startswith("!") and not h.startswith("!"):
            a, b = load_blob(arch, p), load_blob(arch, h)
            fa, fb = facts(a), per[d]
            entry["kind"] = change_kind(a, b)
            entry["version"] = [fa["version"], fb["version"]] if fa["version"] != fb["version"] else None
            entry["volume_delta"] = fb["text_volume"] - fa["text_volume"]
            entry["pressure_added"] = sorted(set(fb["pressure"]) - set(fa["pressure"]))
            entry["pressure_removed"] = sorted(set(fa["pressure"]) - set(fb["pressure"]))
        changes.append(entry)

    first_id, first = lists[0]
    summary = summarize({d: state[d] for d in first}, per, changes, paths)
    summary["signature_check"] = sig_check
    summary["previous_day"] = prev_day
    # Lists added later are reported apart, so the first series stays comparable over time.
    summary["lists"] = {lid: summarize({d: state[d] for d in doms}, per, changes, paths) for lid, doms in lists[1:]}
    wjson(os.path.join(arch, "a2a", "changes", day + ".json"), {"summary": summary, "changes": changes})
    return summary


def main(argv):
    if not argv:
        sys.exit(__doc__)
    if argv[0] == "init-panel":
        print(init_panel(argv[1]), "domains in the A2A panel")
    elif argv[0] == "add-list":
        # add-list <id> <YYYY-MM-DD> <method text> <domains.json>
        print(add_list(argv[1], argv[2], argv[3], argv[4]), "domains added")
    elif argv[0] == "run":
        day = argv[argv.index("--date") + 1] if "--date" in argv else dt.date.today().isoformat()
        default = os.path.join(HERE, "archive")
        arch = argv[argv.index("--arch") + 1] if "--arch" in argv else default
        print(json.dumps(step(day, arch, auto_opt_out=os.path.abspath(arch) == default), ensure_ascii=False, indent=1))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
