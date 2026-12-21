"""Downloads Smithery's most used servers (useCount) and their tools.
Usage: python3 -I research/download_smithery_top.py <out.json> [n=600]
"""
import json, sys, time, urllib.request, urllib.parse, concurrent.futures as cf
UA = {"User-Agent": "factcard-research/0.1 (MCP inventory measurement)"}
def get(u):
    for a in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 * (a + 1))
        except Exception:
            time.sleep(2 * (a + 1))
    return None
n = int(sys.argv[2]) if len(sys.argv) > 2 else 600
# Pagination returns duplicates: we de-duplicate and sort by useCount ourselves.
seen, page, empty = {}, 1, 0
while page <= 120 and empty < 5:
    d = get(f"https://registry.smithery.ai/servers?pageSize=100&page={page}")
    if not d or not d.get("servers"): break
    before = len(seen)
    for s in d["servers"]: seen.setdefault(s["qualifiedName"], s)
    empty = empty + 1 if len(seen) == before else 0
    page += 1
lst = sorted(seen.values(), key=lambda s: -(s.get("useCount") or 0))[:n]
print(len(seen), "unique over", page - 1, "pages", file=sys.stderr)
def detail(s):
    d = get("https://registry.smithery.ai/servers/" + urllib.parse.quote(s["qualifiedName"], safe="@/"))
    return {"qualifiedName": s["qualifiedName"], "displayName": s.get("displayName"), "useCount": s.get("useCount"),
            "verified": s.get("verified"), "remote": s.get("remote"),
            "tools": (d or {}).get("tools") or [], "detail_ok": d is not None}
with cf.ThreadPoolExecutor(4) as ex:
    out = list(ex.map(detail, lst))
json.dump({"downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "servers": out}, open(sys.argv[1], "w"))
print(len(out), "servers,", sum(1 for s in out if s["tools"]), "with tools; useCount range", out[0]["useCount"], "-", out[-1]["useCount"])
