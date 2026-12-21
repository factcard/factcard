#!/usr/bin/env python3
"""Verifies the signatures carried by live A2A Agent Cards.
Usage: python3 -I research/verify_a2a_signatures.py <domains.json> [--out results.json]
  <domains.json>: a JSON list of hosts (for example a list of the A2A panel).
Needs the `cryptography` package (the only script of the lab that is not standard library only).

Method (A2A specification, AgentCardSignature): detached JWS over the card without its
`signatures` field, canonicalised with JCS (RFC 8785). Signing input:
  BASE64URL(protected header) "." BASE64URL(JCS(card without "signatures"))
Key resolution, in this order, each reported apart:
  jwk in the protected header | jku in the protected header (JWKS fetched, key chosen by kid) |
  jwk in the unprotected header (not covered by the signature: weaker) |
  none of these: /.well-known/jwks.json on the card's own host, matched by kid (heuristic).
Non-JWS proofs (W3C Data Integrity style, did:web) are tried with the same payload when the DID
document can be fetched; anything else is "not verifiable".
Requests: the card itself (one GET, as the daily panel) and the key documents it names. Nothing else.
Outcome per signature: valid | invalid | key_not_found | unsupported | malformed.
"""
import base64
import json
import os
import sys
import urllib.request

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "observatory"))
import a2a as A2A                # noqa: E402  (same fetch as the daily panel)

TIMEOUT = 15


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def b64e(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


# --- JCS (RFC 8785) for JSON values produced by json.loads ------------------------------------

def _num(x):
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError("non-finite number")
    if x.is_integer() and abs(x) < 1e21:
        return str(int(x))
    r = repr(x)
    if "e" in r:  # ECMAScript style exponent: 1e-07 -> 1e-7, 1e+22 stays
        m, e = r.split("e")
        r = f"{m}e{int(e):+d}" if int(e) > 0 else f"{m}e{int(e)}"
    return r


def jcs(v):
    if v is None:
        return "null"
    if isinstance(v, (bool, int, float)):
        return _num(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ",".join(jcs(x) for x in v) + "]"
    if isinstance(v, dict):
        keys = sorted(v, key=lambda k: k.encode("utf-16-be"))
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + jcs(v[k]) for k in keys) + "}"
    raise TypeError(type(v))


# --- Keys -------------------------------------------------------------------------------------

CURVES = {"P-256": ec.SECP256R1(), "P-384": ec.SECP384R1(), "P-521": ec.SECP521R1(), "secp256k1": ec.SECP256K1()}


def public_key(jwk):
    kty = jwk.get("kty")
    if kty == "EC":
        curve = CURVES[jwk["crv"]]
        x, y = int.from_bytes(b64d(jwk["x"]), "big"), int.from_bytes(b64d(jwk["y"]), "big")
        return ec.EllipticCurvePublicNumbers(x, y, curve).public_key()
    if kty == "OKP" and jwk.get("crv") == "Ed25519":
        return ed25519.Ed25519PublicKey.from_public_bytes(b64d(jwk["x"]))
    if kty == "RSA":
        return rsa.RSAPublicNumbers(int.from_bytes(b64d(jwk["e"]), "big"), int.from_bytes(b64d(jwk["n"]), "big")).public_key()
    raise ValueError(f"unsupported key {kty}/{jwk.get('crv')}")


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": A2A.UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read(A2A.MAX_BYTES).decode("utf-8-sig"))


def from_jwks(doc, kid):
    keys = doc.get("keys") if isinstance(doc, dict) else None
    if not isinstance(keys, list):
        return None
    if kid is not None:
        keys = [k for k in keys if isinstance(k, dict) and k.get("kid") == kid] or []
    return keys[0] if len(keys) == 1 or (keys and kid is not None) else None


def verify_raw(key, alg, signing_input, sig):
    if alg in ("ES256", "ES256K", "ES384", "ES512"):
        n = len(sig) // 2
        der = encode_dss_signature(int.from_bytes(sig[:n], "big"), int.from_bytes(sig[n:], "big"))
        h = {"ES256": hashes.SHA256(), "ES256K": hashes.SHA256(), "ES384": hashes.SHA384(), "ES512": hashes.SHA512()}[alg]
        key.verify(der, signing_input, ec.ECDSA(h))
    elif alg in ("EdDSA", "Ed25519"):
        key.verify(sig, signing_input)
    elif alg in ("RS256", "PS256"):
        pad = padding.PKCS1v15() if alg == "RS256" else padding.PSS(padding.MGF1(hashes.SHA256()), 32)
        key.verify(sig, signing_input, pad, hashes.SHA256())
    else:
        raise ValueError(f"unsupported alg {alg}")


# --- One card -----------------------------------------------------------------------------------

def check_jws(card, host, s):
    out = {"format": "jws"}
    try:
        prot = json.loads(b64d(s["protected"]))
        sig = b64d(s["signature"])
    except Exception:
        return {**out, "outcome": "malformed"}
    alg, kid = prot.get("alg"), prot.get("kid")
    out["alg"] = alg
    payload = {k: v for k, v in card.items() if k != "signatures"}
    signing_input = (s["protected"] + "." + b64e(jcs(payload).encode())).encode()
    candidates = []
    if isinstance(prot.get("jwk"), dict):
        candidates.append(("protected_jwk", lambda: prot["jwk"]))
    if isinstance(prot.get("jku"), str):
        candidates.append(("jku", lambda: from_jwks(get_json(prot["jku"]), kid)))
    hdr = s.get("header") if isinstance(s.get("header"), dict) else {}
    if isinstance(hdr.get("jwk"), dict):
        candidates.append(("unprotected_jwk", lambda: hdr["jwk"]))
    if not candidates:
        candidates.append(("host_jwks_guess", lambda: from_jwks(get_json(f"https://{host}/.well-known/jwks.json"), kid)))
    tried = []
    for source, get in candidates:
        try:
            jwk = get()
        except Exception:
            tried.append(f"{source}:unreachable")
            continue
        if not jwk:
            tried.append(f"{source}:no_matching_key")
            continue
        try:
            key = public_key(jwk)
        except Exception as e:
            tried.append(f"{source}:{e}")
            continue
        try:
            verify_raw(key, alg, signing_input, sig)
            return {**out, "outcome": "valid", "key_source": source, "tried": tried}
        except InvalidSignature:
            tried.append(f"{source}:invalid")
        except Exception as e:
            tried.append(f"{source}:{e}")
    if any(t.endswith(":invalid") for t in tried):
        return {**out, "outcome": "invalid", "tried": tried}
    if any("unsupported" in t for t in tried):
        return {**out, "outcome": "unsupported", "tried": tried}
    return {**out, "outcome": "key_not_found", "tried": tried}


def check_di(card, s):
    """Data Integrity style proof ({type, proofValue, verificationMethod|did}); Ed25519 only."""
    out = {"format": "proof", "type": s.get("type")}
    did = s.get("did") or str(s.get("verificationMethod") or "").split("#")[0]
    if not did.startswith("did:web:"):
        return {**out, "outcome": "key_not_found", "tried": [f"unresolvable DID method {did.split(':')[1] if ':' in did else did}"]}
    url = "https://" + did[len("did:web:"):].replace(":", "/") + "/.well-known/did.json"
    try:
        doc = get_json(url)
    except Exception:
        return {**out, "outcome": "key_not_found", "tried": ["did:web document unreachable"]}
    keys = []
    for vm in doc.get("verificationMethod") or []:
        if isinstance(vm, dict) and isinstance(vm.get("publicKeyJwk"), dict):
            keys.append(vm["publicKeyJwk"])
        elif isinstance(vm, dict) and isinstance(vm.get("publicKeyMultibase"), str) and vm["publicKeyMultibase"].startswith("z"):
            keys.append({"multibase": vm["publicKeyMultibase"]})
    payload = jcs({k: v for k, v in card.items() if k != "signatures"}).encode()
    raw = None
    for dec in (lambda v: base64.b64decode(v + "=" * (-len(v) % 4)), b64d):
        try:
            raw = dec(s["proofValue"]); break
        except Exception:
            pass
    if raw is None or not keys:
        return {**out, "outcome": "key_not_found" if not keys else "malformed", "tried": []}
    for k in keys:
        try:
            if "multibase" in k:
                pub = _b58(k["multibase"][1:])
                pub = pub[2:] if pub[:2] == b"\xed\x01" else pub
                key = ed25519.Ed25519PublicKey.from_public_bytes(pub)
            else:
                key = public_key(k)
            key.verify(raw, payload)
            return {**out, "outcome": "valid", "key_source": "did_web"}
        except Exception:
            continue
    return {**out, "outcome": "invalid", "tried": ["did_web:invalid with JCS payload"]}


def _b58(s):
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = 0
    for c in s:
        n = n * 58 + alphabet.index(c)
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return b"\0" * (len(s) - len(s.lstrip("1"))) + b


def verify_card(card, host):
    """Best outcome over the card's signatures (valid > invalid > key_not_found > unsupported > malformed),
    or None when the card carries no signature. Used by the daily A2A panel."""
    sigs = card.get("signatures")
    if not isinstance(sigs, list) or not sigs:
        return None
    res = []
    for s in sigs:
        if isinstance(s, dict) and "protected" in s and "signature" in s:
            res.append(check_jws(card, host, s)["outcome"])
        elif isinstance(s, dict) and "proofValue" in s:
            res.append(check_di(card, s)["outcome"])
        else:
            res.append("unsupported")
    for o in ("valid", "invalid", "key_not_found", "unsupported", "malformed"):
        if o in res:
            return o
    return res[0]


def check(host):
    r = A2A.fetch(host)
    if r["status"] != "ok":
        return {"host": host, "card": r["status"], "signatures": []}
    sigs = r["card"].get("signatures")
    res = []
    for s in sigs if isinstance(sigs, list) else []:
        if isinstance(s, dict) and "protected" in s and "signature" in s:
            res.append(check_jws(r["card"], host, s))
        elif isinstance(s, dict) and "proofValue" in s:
            res.append(check_di(r["card"], s))
        else:
            res.append({"format": "other", "outcome": "unsupported"})
    return {"host": host, "card": "ok", "signatures": res}


def main(argv):
    hosts = json.load(open(argv[0]))
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(8) as ex:
        results = list(ex.map(check, hosts))
    signed = [r for r in results if r["signatures"]]
    import collections
    best = collections.Counter()
    for r in signed:
        oc = [s["outcome"] for s in r["signatures"]]
        best["valid" if "valid" in oc else oc[0]] += 1
    print("hosts", len(hosts), "| cards served", sum(r["card"] == "ok" for r in results), "| with signatures", len(signed))
    print("per card (best signature)", dict(best))
    print("per signature", dict(collections.Counter(s["outcome"] for r in signed for s in r["signatures"])),
          "| formats", dict(collections.Counter(s["format"] for r in signed for s in r["signatures"])),
          "| algorithms", dict(collections.Counter(s.get("alg") for r in signed for s in r["signatures"] if s.get("alg"))),
          "| key sources of valid", dict(collections.Counter(s.get("key_source") for r in signed for s in r["signatures"] if s["outcome"] == "valid")))
    if out:
        with open(out, "w") as f:
            json.dump(signed, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main(sys.argv[1:])
