# Data · Adoption of DNS identity and discovery mechanisms (11 December 2026)

**Question**: among the domains that publish an Agent Card, how many also publish one of the DNS mechanisms proposed at the IETF ([drafts](2026-12-ietf-identity-drafts.md))?

**Method**: the 310 domains of the SECCARD corpus + the endpoint hosts declared in their cards (443 hosts in total), queried on 2026-12-11 at 17:46 UTC via DNS-over-HTTPS (public validating resolver `dns.google`). About 5,300 queries, no errors. A record is counted only if it has the expected form; positive answers were cross-checked with a random label (no wildcards). Script: [`research/measure_dns_adoption.py`](../../research/measure_dns_adoption.py); raw data: [`raw/2026-12-dns-adoption.json`](raw/2026-12-dns-adoption.json).

**Re-measured on 2026-12-12 at 17:07 UTC** (same script, same resolver, data: [`raw/2026-12-12-dns-adoption.json`](raw/2026-12-12-dns-adoption.json)): **identical results**, domain by domain (301 domains resolving, 58 DNSSEC-signed, the same 14 DNS-AID domains, none appeared or disappeared, 0 errors). Expected 24 hours apart; the point is to check that the measurement is stable and reproducible.

**Re-measured on 2026-12-18 at 16:51 UTC** before report #0 (same script, same resolver, data: [`raw/2026-12-18-dns-adoption.json`](raw/2026-12-18-dns-adoption.json)): **one new DNS-AID domain** (15 instead of 14; an organisation index plus five MCP endpoints, in the old format, without a card digest and without DNSSEC), still **0** card pinned, 0 in the DAWN -00 format, 0 for ANS v2, ApertoID, DNSid and AgIS. 303 domains resolve (301 on 11 Dec); 54 are DNSSEC-signed and validated (58 on 11 Dec: four domains changed state, three of which now resolve without DNSSEC).

## Results

| Mechanism | Record looked for | Domains (of 310) |
|---|---|---|
| **DNS-AID** (all versions) | SVCB `_index._agents`, `_a2a._agents`, `_mcp._agents` | **14** |
| · of which organisation index | SVCB `_index._agents` | 11 |
| · of which new DAWN -00 format (`proto=`, `well-known=` on the host) | SVCB on the host | **0** |
| · of which card digest (`cap-sha256`, `desc-ref-digest`) | SVCB parameter | **0** |
| ANS | TXT `_ans-badge` (v2) | 0 |
| ANS, old format | TXT `_ans` (`v=ans1`) | 1 |
| AID | TXT `_agent` | 1 (old `aid1` format) |
| ApertoID | TXT `_apertoid` (policy) | 0 |
| DNSid | TXT `_dnsid` | 0 |
| AgIS | TXT `_agis.<name>` (name guessed) | 0 |
| DNS-AID control check | TXT `_agents-challenge` | 0 |
| **Card pinned by digest, all mechanisms combined** | | **0** |

Context:
- 301 domains still resolve; 9 have disappeared since the SECCARD crawl.
- **DNSSEC**: 58 of 310 domains (19 %) are signed and validated. Of the 14 publishing DNS-AID, **12** are: those adopting DNS-AID also follow the draft's DNSSEC requirement.
- 10 of the 14 DNS-AID domains use Cloudflare's DNS servers (cause not established: a tool, a tutorial or simple market share).

## What the DNS-AID records show

- They follow **the old version of the draft** (`_a2a._agents`, `_mcp._agents`, `alpn=a2a` or `alpn=mcp`), not the DAWN version published on 2 November 2026: early adopters aim at a target that has already moved.
- Many are **minimal** (`alpn=h2 port=443` pointing to the website): they say "there is an agent here" without saying which one or how to verify it.
- A few point to **another domain** (an MCP endpoint on `*.workers.dev`) or use **private keys** (`key65400=…/server-card.json`, `key65409=ai-catalog.json`): delegation and extensions are already improvised.
- Adopters are small sites (agency, ride-hailing driver, plumber, portfolio, blog), as with the cards themselves.

## Takeaways

1. **DNS identity for agents is close to zero**: no domain pins its card, and we found no current-format key or delegation record (one domain each for the old ANS and AID formats). The identity drafts (ANS v2, ApertoID, AgIS, DNSid) have no visible deployment in this corpus.
2. **DNS discovery has started**, from the bottom: 14 of 310 domains (4.5 %) publish DNS-AID, with DNSSEC. It is the only mechanism in real use.
3. **Formats already diverge** between deployments and the current draft. A verifier must read several revisions and report it.
4. We found no other published measurement of this kind: it is a starting point for the historical series and a possible contribution to the DAWN group.

## Limits

- SECCARD corpus only: biased towards domains serving a card at `.well-known`.
- ApertoID: only the `_apertoid.<domain>` policy is looked up; agent declarations require a selector we cannot guess.
- AgIS: agent name guessed from the card name; partial coverage.
- One resolver; DNS changes.
