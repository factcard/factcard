"""Measures adoption of DNS mechanisms for agent identity / discovery
on the domains of the SECCARD corpus (310 Agent Cards).
Queries, via DNS-over-HTTPS (public validating resolver), for each domain
serving a card and each endpoint host declared in the card:
  DNS-AID (DAWN -00)        SVCB _index._agents.H ; SVCB H (proto / well-known)
  DNS-AID (old dnsop)       SVCB _a2a._agents.H, _mcp._agents.H
  DNS-AID DCV               TXT  _agents-challenge.H
  ANS v2                    TXT  _ans-badge.H, _ans.H
  ApertoID                  TXT  _apertoid.H   (policy; declarations require an unknown selector)
  AgIS                      TXT  _agis.<card-name>.H (guessed name: partial coverage)
  DNSid                     TXT  _dnsid.H
  AID                       TXT  _agent.H
  DNSSEC                    AD bit on the A query for H
A record only counts if it has the expected shape (version prefix,
SVCB type), to rule out generic TXT records (wildcards).
Usage:
    python3 -I research/measure_dns_adoption.py <in_the_wild_corpus_310.json> <output.json>
"""
import json, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

DOH = "https://dns.google/resolve"
UA = "factcard-research/0.1 (DNS adoption measurement)"

def q(name, rtype, tries=3):
    url = DOH + "?" + urllib.parse.urlencode({"name": name, "type": rtype})
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/dns-json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.load(r)
        except Exception as e:  # noqa
            err = str(e); time.sleep(1.5 * (i + 1))
    return {"error": err}

def answers(resp, rtype_num):
    return [a["data"] for a in resp.get("Answer", []) if a.get("type") == rtype_num]

TXT, SVCB, A = 16, 64, 1
CHECKS = [
    # (key, name prefix, type, number, validator)
    ("dnsaid_index",  "_index._agents.", "SVCB", SVCB, lambda d: True),
    ("dnsaid_old_a2a", "_a2a._agents.",  "SVCB", SVCB, lambda d: True),
    ("dnsaid_old_mcp", "_mcp._agents.",  "SVCB", SVCB, lambda d: True),
    ("dnsaid_dcv",    "_agents-challenge.", "TXT", TXT, lambda d: "token=" in d or "bnd-req=" in d),
    ("ans_badge",     "_ans-badge.",     "TXT", TXT, lambda d: "ans-badge1" in d),
    ("ans_txt",       "_ans.",           "TXT", TXT, lambda d: "ans" in d.lower()),
    ("apertoid",      "_apertoid.",      "TXT", TXT, lambda d: "APERTOID1" in d.upper()),
    ("dnsid",         "_dnsid.",         "TXT", TXT, lambda d: "DNSid1" in d),
    ("aid",           "_agent.",         "TXT", TXT, lambda d: re.search(r"\bv=aid\d", d) is not None),
]

def hosts_of(rec):
    dom = rec["domain"].lower().strip(".")
    c = rec["card"] if isinstance(rec["card"], dict) else {}
    urls = []
    for k in ("url", "serviceUrl"):
        if isinstance(c.get(k), str): urls.append(c[k])
    si = c.get("supportedInterfaces")
    if isinstance(si, list):
        for i in si:
            if isinstance(i, dict):
                for k in ("url", "serviceUrl"):
                    if isinstance(i.get(k), str): urls.append(i[k])
    hs = {dom}
    for u in urls:
        m = re.match(r"\s*\w+://([^/:?#]+)", u)
        if m:
            h = m.group(1).lower().strip(".")
            if h and not re.match(r"^(localhost|[\d.]+|\[.*\])$", h) and "." in h:
                hs.add(h)
    return dom, sorted(hs)

def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s[:63] or None

def measure(rec):
    dom, hosts = hosts_of(rec)
    out = {"domain": dom, "hosts": {}}
    name = slug(rec["card"].get("name") if isinstance(rec["card"], dict) else None)
    for h in hosts:
        r = {}
        a = q(h, "A")
        r["resolves"] = bool(answers(a, A))
        r["dnssec_ad"] = bool(a.get("AD"))
        r["a_error"] = a.get("error")
        for key, pre, t, num, ok in CHECKS:
            resp = q(pre + h, t)
            data = [d for d in answers(resp, num) if ok(d)]
            if data: r[key] = data
        sv = q(h, "SVCB")
        data = [d for d in answers(sv, SVCB) if "proto=" in d or "well-known=" in d or "key65" in d]
        if data: r["dnsaid_host_svcb"] = data
        if name:
            resp = q(f"_agis.{name}.{h}", "TXT")
            data = [d for d in answers(resp, TXT) if "agis=" in d]
            if data: r["agis"] = data
        out["hosts"][h] = r
    return out

if __name__ == "__main__":
    recs = json.load(open(sys.argv[1]))["results"]
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(measure, recs))
    json.dump({"measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "resolver": DOH, "results": res}, open(sys.argv[2], "w"), indent=1, sort_keys=True)
    print("ok", len(res))
