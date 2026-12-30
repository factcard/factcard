"""Retrieves the tool list (tools/list) of remote MCP servers in the official registry.
Read-only: initialize + notifications/initialized + tools/list, without authentication,
without calling any tool. streamable-http transport only. 15 s timeout, 8 in parallel.
Usage: python3 -I research/probe_mcp_tools.py <registry.json> <out.json> [sample_size]
"""
import json, os, sys, urllib.parse, urllib.request, concurrent.futures as cf, time

UA = "factcard-research/0.1 (read-only MCP tools/list; +https://factcard.dev/probing)"

OPTOUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "observatory", "optout.txt")


def optout_hosts(path=None):
    """Hosts never to contact, on request or after repeated 403 (a leading "*." also covers subdomains)."""
    path = path or OPTOUT_FILE
    if not os.path.exists(path):
        return set()
    return {l.split("#")[0].strip().lower() for l in open(path) if l.split("#")[0].strip()}


def optout_kinds(path=None):
    """{host: "auto_403" | "requested"}: lines added by the program after three HTTP 403 start their
    comment with "auto"; every other line is a request made by a person."""
    path = path or OPTOUT_FILE
    out = {}
    for l in open(path) if os.path.exists(path) else []:
        host, _, note = l.partition("#")
        if host.strip():
            out[host.strip().lower()] = "auto_403" if note.strip().startswith("auto") else "requested"
    return out


def excluded_kind(url, kinds):
    """Why a host is not contacted. A request wins over an automatic exclusion. None: not excluded."""
    found = {k for o, k in kinds.items() if opted_out(url, {o})}
    return "requested" if "requested" in found else "auto_403" if found else None


def opted_out(url, hosts):
    h = (urllib.parse.urlparse(url).hostname or "").lower()
    return h in hosts or any(o.startswith("*.") and (h == o[2:] or h.endswith(o[1:])) for o in hosts)

H = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
     "User-Agent": UA}

def rpc(url, body, sid=None, timeout=15):
    h = dict(H)
    if sid: h["Mcp-Session-Id"] = sid; h["MCP-Protocol-Version"] = "2025-06-18"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        sid2 = r.headers.get("Mcp-Session-Id") or sid
        ct = r.headers.get("Content-Type", "")
        raw = r.read(4_000_000).decode("utf-8", "replace")
    if "event-stream" in ct:
        msg = None
        for line in raw.splitlines():
            if line.startswith("data:"):
                try:
                    j = json.loads(line[5:].strip())
                    if j.get("id") == body.get("id"): msg = j
                except Exception: pass
        return msg, sid2
    return (json.loads(raw) if raw.strip() else None), sid2

def probe(url):
    t = time.time()
    try:
        init, sid = rpc(url, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "factcard-research", "version": "0.1"}}})
        if not init or "result" not in init:
            return {"url": url, "status": "init_failed", "detail": str(init)[:200]}
        try: rpc(url, {"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
        except Exception: pass
        tools, cursor, pages = [], None, 0
        while pages < 5:
            p = {"cursor": cursor} if cursor else {}
            res, sid = rpc(url, {"jsonrpc": "2.0", "id": 2 + pages, "method": "tools/list", "params": p}, sid)
            if not res or "result" not in res:
                return {"url": url, "status": "list_failed", "detail": str(res)[:200],
                        "serverInfo": init["result"].get("serverInfo"),
                        "instructions": init["result"].get("instructions")}
            tools += res["result"].get("tools", []); cursor = res["result"].get("nextCursor"); pages += 1
            if not cursor: break
        return {"url": url, "status": "ok", "serverInfo": init["result"].get("serverInfo"),
                "instructions": init["result"].get("instructions"), "tools": tools,
                "secs": round(time.time() - t, 1)}
    except urllib.error.HTTPError as e:
        return {"url": url, "status": f"http_{e.code}"}
    except Exception as e:
        return {"url": url, "status": "error", "detail": type(e).__name__ + ": " + str(e)[:150]}

def main():
    reg = json.load(open(sys.argv[1]))
    reg = reg.get("servers", reg) if isinstance(reg, dict) else reg
    urls = {}
    for s in reg:
        sv = s["server"]; meta = s.get("_meta", {}).get("io.modelcontextprotocol.registry/official", {})
        if not meta.get("isLatest") or meta.get("status") != "active": continue
        for r in sv.get("remotes") or []:
            u = r.get("url", "")
            if r.get("type") == "streamable-http" and u.startswith("https://") and "{" not in u:
                urls.setdefault(u, sv["name"])
    # A single endpoint per host (gateways publish thousands of entries),
    # then a fixed-seed random sample.
    import random, urllib.parse
    byhost = {}
    for u in sorted(urls):
        byhost.setdefault(urllib.parse.urlparse(u).hostname, u)
    # Options (environment variables) to draw a validation sample:
    #   PROBE_SEED     draw seed (default 20261211)
    #   PROBE_EXCLUDE  comma-separated result files already probed: their hosts are excluded
    import os
    oo = optout_hosts()
    byhost = {h: u for h, u in byhost.items() if not opted_out(u, oo)}
    for f in filter(None, os.environ.get("PROBE_EXCLUDE", "").split(",")):
        for r in json.load(open(f))["results"]:
            byhost.pop(urllib.parse.urlparse(r["url"]).hostname, None)
    n = int(sys.argv[3]) if len(sys.argv) > 3 else len(byhost)
    pick = sorted(byhost.values()); random.Random(int(os.environ.get("PROBE_SEED", "20261211"))).shuffle(pick)
    urls = {u: urls[u] for u in pick[:n]}
    print(len(byhost), "hosts,", len(urls), "sampled", file=sys.stderr)
    out = []
    with cf.ThreadPoolExecutor(8) as ex:
        for i, res in enumerate(ex.map(probe, list(urls))):
            res["name"] = urls[res["url"]]; out.append(res)
            if i % 200 == 0: print(i, file=sys.stderr)
    json.dump({"probed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "results": out},
              open(sys.argv[2], "w"))

if __name__ == "__main__":
    main()
