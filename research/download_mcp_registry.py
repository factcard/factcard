"""Downloads the official MCP registry (latest version of each server).
Usage: python3 -I research/download_mcp_registry.py <out.json>
"""
import json, urllib.request, urllib.parse, sys, time
out, cur, seen = [], None, set()
while True:
    q = {"limit": 100, "version": "latest"}
    if cur: q["cursor"] = cur
    u = "https://registry.modelcontextprotocol.io/v0/servers?" + urllib.parse.urlencode(q)
    for a in range(5):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "factcard-research/0.1"}), timeout=30)); break
        except Exception as e:
            print("retry", a, e, file=sys.stderr); time.sleep(2 * (a + 1))
    else:
        sys.exit("failed at cursor %s" % cur)
    out += d["servers"]; cur = d.get("metadata", {}).get("nextCursor")
    if not cur or not d["servers"] or cur in seen: break
    seen.add(cur)
json.dump({"downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "servers": out}, open(sys.argv[1], "w"))
print(len(out))
