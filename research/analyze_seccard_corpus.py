"""Descriptive analysis of SECCARD's "in the wild" corpus (310 real Agent Cards).
Data source: https://github.com/cps-sec/seccard (data/, CC BY 4.0 licence),
paper arXiv 2611.18887. Throwaway research script, not product code.
Usage:
    git clone --depth 1 https://github.com/cps-sec/seccard /tmp/seccard
    python3 -I research/analyze_seccard_corpus.py /tmp/seccard/data/in_the_wild_corpus/in_the_wild_corpus_310.json
Annotated results: docs/data/2026-12-seccard-corpus.md
"""
import json,sys,collections,hashlib,re
d=json.load(open(sys.argv[1]))['results']
C=collections.Counter
def c(f): return C(f(r) for r in d)
print("N",len(d))
print("trust",c(lambda r:r['trust']))
print("ensemble",c(lambda r:r['ensemble_verdict']))
print("sigs present",c(lambda r:r['signatures_present']), "signer",[r['signer_identity'] for r in d if r['signer_identity']][:10])
print("tier",c(lambda r:r['tier']))
cards=[r['card'] for r in d]
print("spec/protocol version", C(str(x.get('protocolVersion') or x.get('spec_version') or x.get('version_proto')) for x in cards).most_common(15))
print("has supportedInterfaces",sum('supportedInterfaces' in x for x in cards),"has url",sum('url' in x for x in cards),"preferredTransport",C(x.get('preferredTransport') for x in cards))
print("securitySchemes present",sum(bool(x.get('securitySchemes')) for x in cards))
st=C()
for x in cards:
    ss=x.get('securitySchemes') or {}
    if isinstance(ss,dict):
        for v in ss.values():
            if isinstance(v,dict): st[v.get('type') or next(iter(v.keys()),None)]+=1
print("scheme types",st)
print("security/securityRequirements present",sum(bool(x.get('security') or x.get('securityRequirements')) for x in cards))
print("provider present",sum(bool(x.get('provider')) for x in cards))
print("docUrl",sum(bool(x.get('documentationUrl')) for x in cards))
print("extensions",sum(bool((x.get('capabilities') or {}).get('extensions') if isinstance(x.get('capabilities'),dict) else 0) for x in cards))
ext=C()
for x in cards:
    cap=x.get('capabilities')
    if isinstance(cap,dict):
        for e in cap.get('extensions') or []:
            if isinstance(e,dict): ext[e.get('uri')]+=1
print("ext uris",ext.most_common(10))
# hosting
def host(r):
    dom=r['domain']; u=r['card'].get('url') or ''
    if not u and isinstance(r['card'].get('supportedInterfaces'),list) and r['card']['supportedInterfaces']:
        u=r['card']['supportedInterfaces'][0].get('url','')
    m=re.match(r'https?://([^/:]+)',u or '')
    h=m.group(1) if m else ''
    return dom,h
plat=C()
same=0
for r in d:
    dom,h=host(r)
    for p in ['vercel.app','run.app','railway.app','onrender.com','herokuapp','fly.dev','workers.dev','ngrok','localhost','127.0.0.1','0.0.0.0','netlify','github.io','replit','azurewebsites','amazonaws','modal.run','hf.space','pages.dev']:
        if p in h: plat[p]+=1
    if h and (h==dom or h.endswith('.'+dom)): same+=1
print("endpoint same domain as card",same, "platforms",plat)
print("tld",C(r['domain'].rsplit('.',1)[-1] for r in d).most_common(10))
# dupes
def norm(x):
    y={k:v for k,v in x.items() if k not in('url','provider','supportedInterfaces','documentationUrl','iconUrl')}
    return hashlib.sha256(json.dumps(y,sort_keys=True).encode()).hexdigest()
h=C(norm(x) for x in cards); print("dup groups",[n for n in h.values() if n>1])
nm=C((x.get('name') or '').strip().lower() for x in cards); print("dup names",[(k,v) for k,v in nm.most_common(15) if v>1])
print("skills count dist",C(min(len(x.get('skills') or []) if isinstance(x.get('skills'),list) else -1,10) for x in cards))
kw=C()
words=['x402','usdc','crypto','base','solana','payment','pay','trading','wallet','mcp','seo','marketing','hello','test','demo','weather','travel','health','legal','finance']
for x in cards:
    t=json.dumps(x).lower()
    for w in words:
        if re.search(r'\b'+w+r'\b',t): kw[w]+=1
print("keywords",kw.most_common())
print("x402 or ap2 in extensions/text", sum('x402' in json.dumps(x).lower() for x in cards), sum('ap2' in json.dumps(x).lower() for x in cards))
