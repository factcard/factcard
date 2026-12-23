# Data · Do signed A2A Agent Cards verify? (15 December 2026)

Question: the [GitHub measurement](2026-12-a2a-github-cards.md) found 16 live hosts serving an Agent Card with a `signatures` field, where the SECCARD crawl had found none. Do those signatures verify, and what do they prove?

**Method**: script [`research/verify_a2a_signatures.py`](../../research/verify_a2a_signatures.py) (the only lab script that needs a package beyond the standard library: `cryptography`). Raw output: [`raw/2026-12-a2a-signatures.txt`](raw/2026-12-a2a-signatures.txt).

- **What is signed**, following the A2A specification (AgentCardSignature): a detached JWS over the card without its `signatures` field, canonicalised with JCS (RFC 8785). Signing input: `BASE64URL(protected header) "." BASE64URL(JCS(card))`.
- **Where the key comes from**, tried in this order and reported apart: a `jwk` in the protected header; a `jku` (JWKS URL) in the protected header, key chosen by `kid`; a `jwk` in the unprotected header; failing all three, `/.well-known/jwks.json` on the card's own host, matched by `kid`.
- **Other proof formats** (W3C Data Integrity style, `Ed25519Signature2020`): verified over the same canonical payload when the key can be fetched from a `did:web` document.
- When a signature fails, four other serialisations of the card are also tried (sorted ASCII JSON, unsorted compact JSON, JCS with an empty or with the full `signatures` field), so that a failure is not an artefact of our canonicalisation.
- Requests: the card (one `GET`, as in the daily panel) and the key documents the card names. Signatures are only checked: no key is trusted or scored.

## Results

| Measure | Value |
|---|---|
| Hosts serving a signed card | 16 (12 registered domains) |
| Formats | 15 JWS (ES256: 11, ES256K: 2, EdDSA: 2), 3 Data Integrity proofs |
| **Cards with a valid signature** | **11** (9 registered domains) |
| Of which: key published on the card's own host | 9 (`jku`: 8; `/.well-known/jwks.json` by `kid`: 1) |
| Of which: key embedded in the signature header | 2 |
| Cards whose signature does not verify | 2 (1 JWS with the published key; 1 proof whose declared digest no longer matches the card) |
| Cards whose key cannot be found | 3 (1 JWS with a `kid` and no key location; 2 proofs naming a DID method that cannot be resolved) |
| Second signatures | 2 cards carry two; in both, the first verifies and the second does not |

## What a valid signature proves here

1. **Integrity, in all 11 cases**: the card served is the card that was signed.
2. **A link to the host, in 9 cases**: the key is published on the same host as the card. That ties the card to whoever controls the host, which HTTPS already does when the card is fetched from there. The gain is **portability**: a copy of the card held by a registry or another agent can still be checked against the publisher's key.
3. **Nothing about identity, in 2 cases**: a key embedded in the signature itself can be produced by anyone; it only shows the card was not altered after signing by the holder of that key.

No card links its key to an identity outside its own host (a registry, a certificate authority, a DNS record). That is the step the IETF and AAIF identity drafts address.

## Takeaways

- **Signing works when it is done**: 11 of 16 signed cards verify with the method of the specification, with three different algorithms. Implementations agree on JCS and detached JWS.
- **Failures look like maintenance, not forgery**: a card edited after signing, a second key not published, a proof format with no resolvable key. A reader that checks signatures would reject these cards; one that only checks presence would accept them.
- **Presence is not verification**: counting the `signatures` field overstates verifiable cards by almost half (16 present, 11 valid; corrected 22 December, first written "about a third").

## Limits

- 16 hosts, found through one source (cards published on GitHub). The SECCARD list (310 domains) has no signed card.
- One point in time: keys rotate and cards change; a failure today may be fixed tomorrow, and the reverse.
- Only the first key matching `kid` is tried; certificate chains (`x5c`, `x5u`) are not followed (none were used).
- Publishers are not named; the figures describe the practice, not the parties.
