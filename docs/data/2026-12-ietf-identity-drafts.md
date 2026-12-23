# Data · IETF drafts on agent discovery and identity (December 2026)

Read on 11 December 2026. All drafts cited are **individual submissions**: none is adopted by a working group, none is an RFC, all may change or expire. Some sections were read only in summary (flagged in each entry).

## Overview

| Draft | Role | Authors (affiliation) | Rev. / date / expiry | Announced implementation |
|---|---|---|---|---|
| **DAWN** (working group) | Framework: **discovery** only | Chairs: Alibaba, Cisco | Chartered; meetings at IETF 126 (Jul. 2026) and 127 (Nov. 2026) | — |
| **DNS-AID** `draft-mozleywilliams-dawn-dnsaid` | Discovery via SVCB | Infoblox, Deutsche Telekom, Amazon, GoDaddy… | -00, 2026-11-02, exp. 2027-05-06 | `dns-aid-core` (Infoblox), per the references |
| **ANS v2** `draft-narajala-courtney-ansv2` | Domain-anchored identity + registry + transparency log | GoDaddy, OWASP, Cisco… | -02, 2026-10-26, exp. 2027-04-29 | Open source, `github.com/agentnameservice` |
| **ApertoID** `draft-ferro-dnsop-apertoid` | Authorisation declared in DNS (SPF/DKIM/DMARC model) | Single author | -02, 2026-08-10, exp. 2027-02-11 | `github.com/ApertoID/apertoid` |
| **AgIS** `draft-ayoub-agis-agent-identity-system` | DNS → card + key binding, signed requests, agent-to-agent delegation | Single author (EPICORTEK) | -00, 2026-06-29, exp. 2026-12-31 | v0.3.0-alpha.3 announced |
| **DNSid** `draft-ihsanullah-dnsid` | Durable identifier of the responsible entity | Identity Digital (registry operator) | -01, 2026-06-29, exp. 2026-12-31 | — |
| **AID** `draft-nemethi-dawn-aid` | Discovery via TXT `_agent.<domain>` | Open Agent Registry | -00, 2026-09-02, exp. 2027-03-06 | "Deployed since mid-2025" (authors' claim) |

About thirty other drafts are attached to DAWN (terminology, use cases, requirements, privacy, DAN, local discovery…).

## The DAWN working group

- "Discovery of Agents With Names", Internet area, chartered after a BoF request at IETF 126.
- **In scope**: how a client discovers the "public properties" of an AI resource before interacting; DNS and mDNS; integrity of discovery information.
- **Explicitly out of scope**: open search, **semantic matching, ranking, selection**; capability catalogues; **agent identity management**; trust management beyond secure exchange.
- Milestones: use cases and terminology mid-2027; **protocol to the IESG end of 2027**; architecture early 2028.

**Reading for Factcard**: the standard being built covers *how to find* an agent. *How to choose it* and *who it is* are outside the charter. Identity is split across several competing individual drafts, with no winner.

## Entries

### DNS-AID (DAWN version, -00)

- SVCB records at the agent name, organisation index at `_index._agents.<domain>`:
  - `agent-name.example.com IN SVCB 1 . alpn=h2,h3 proto=a2a well-known=agent-card.json`
  - `agent-name.example.com IN SVCB 2 . alpn=h2,h3 proto=mcp path=/mcp`
- Parameters listed: `proto`, `proto-ver`, `well-known`, `path`, `desc-ref`, `desc-ref-digest` (SHA-256 of the descriptor's canonical form, encoding unspecified). `policy` and `realm` reserved without syntax.
- DNSSEC: SHOULD (MUST for TLSA). DANE optional.
- Third-party hosting: `TargetName` pointing to a provider; experimental domain-control check via TXT `_agents-challenge.<domain>` (`bnd-req=svc:<agent>@<issuer>`).
- No agent key, no card signature.
- **Key sentence (§ 6.1)**: the retrieved descriptor "*may itself contain instructions hostile to a consumer*". The draft identifies the problem Factcard addresses and leaves it out of scope.
- The previous version (`draft-mozleywilliams-dnsop-dnsaid`, expired) used other names (`_a2a._agents`, `cap`, `cap-sha256`). ANS v2 still cites these old names: the formats are not stable.

### ANS v2 (-02)

- Name: `ans://v{version}.{agentHost}` (e.g. `ans://v1.4.2.travel.example.com`), one registration per version.
- Domain control via ACME-style DNS-01 / HTTP-01 challenge with a registration authority (RA). Public server certificate; optional client identity certificate issued by the RA.
- DNS: default profile based on DNS-AID (SVCB, card digest); badge record `_ans-badge.{agentHost}` TXT `v=ans-badge1; version=v{version}; url={badgeURL}`; optional TLSA.
- **A2A card**: the registrant can publish the **SHA-256 of its card**; the verifier hashes the retrieved card and compares (status token and SVCB).
- Transparency log (Merkle, RFC 9162, COSE receipts, SCITT model).
- Third-party hosting: the "agent hosting platform" can register on the owner's behalf.
- Centralised model around an RA: the most complete, the heaviest, backed by a registrar.

### ApertoID (-02)

- Policy: `_apertoid.<domain>` TXT, e.g. `v=APERTOID1; p=reject; rua=mailto:apertoid@example.com` (`p` = reject / warn / none).
- Per-agent declaration: `<selector>._apertoid.<domain>` TXT with `url=` (https), `k=ed25519`, `pk=` (raw Ed25519 key, base64 without padding), `exp=` (Unix timestamp, ≤ 90 days advised), `type=ai|human|hybrid`.
- **Delegation**: `salesforce._apertoid.example.com` → `v=APERTOID1; include=agent1._apertoid.salesforce.com`; at most two hops (ambiguous wording); revocation checked at each hop.
- Revocation: `v=APERTOID1; status=revoked`.
- Verification results: pass, none, revoked, expired, url_mismatch, key_mismatch, permerror, temperror.
- Without DNSSEC, an "authorisation"-level guarantee (like SPF/DKIM). Per-request signing is deferred to a companion draft (not read).
- Inconsistencies noted: "mandatory expiry" but `exp` required only if `k` is present; expired examples; key-type registry versus an ABNF fixed on Ed25519.

### AgIS (-00)

- Identifier `agent://{domain}/{name}`.
- DNS: `_agis.{name}.{domain}` TXT, e.g. `agis=0.2.2; agent=agent://example.com/support-agent; card=https://example.com/.well-known/agis/agents/support-agent.json`, plus `jkt=` (RFC 7638 key thumbprint) and `card_sha256=` (hex SHA-256 of the canonical card without signature).
- AgIS's own card (not the A2A card), signed JWS EdDSA over JCS. RFC 9421 signed requests, token-based delegation between agents.
- Expires 2026-12-31.

### DNSid (-01)

- `_dnsid.<agent-fqdn>` TXT starting with `v=DNSid1`; entity key (`ek`) separate from operational key (`ku`). Anchors the **responsible entity**, not discovery. Backed by a domain registry operator.

### AID (-00)

- `_agent.<domain>` TXT, e.g. `v=aid2;u=https://api.example.com/mcp;p=mcp;a=pat;s=Example AI Tools`; optional Ed25519 key (`k`), proof via RFC 9421. Lookup on the exact host only.

## What they share (and what Factcard can check today)

1. **A DNS record under a reserved label**: `_agents`, `_index._agents`, `_ans-badge`, `_apertoid`, `_agis`, `_dnsid`, `_agent`. Measurable with a simple DNS query per domain.
2. **A card digest published in DNS** (ANS: card digest; AgIS: `card_sha256`; DNS-AID: `desc-ref-digest`): **this is the common primitive**. Checking "the card I am reading is the one the domain pinned" is feasible whichever draft wins. Canonicalisation differs between drafts: handle scheme by scheme.
3. **A published key** (ApertoID `pk`, AgIS `jkt`, AID `k`), almost always Ed25519.
4. **Delegation to a third party** (ApertoID `include=`, ANS hosting platform, DNS-AID `TargetName` + `_agents-challenge`), with mutually incompatible models.

## What no draft covers

- **Reading** the card: facts, claims, instructions addressed to the model. DNS-AID flags it as a risk, DAWN excludes it from its charter.
- **Measuring adoption** of these mechanisms. AID claims deployment since mid-2025; we found no published figures.
