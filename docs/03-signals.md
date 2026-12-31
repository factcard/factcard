# 03 · Observatory indicators and Factcard signals

Two levels: the observatory's **core indicators** (what is published every day and summarised every quarter) and the **Factcard fiche** (the instrument that measures one source). The normative fiche format is in [08 · Spec](08-factcard-spec.md).

## 0. Core indicators (fixed from one issue to the next)

Rules: same definitions in every issue; every indicator has a script in `research/` or `observatory/`; a method change is announced and the previous value recomputed where possible. No indicator favours a protocol or a draft: we measure the adoption of each.

| # | Theme | Indicator | Baseline (11–12 Dec 2026) | Script | Reproducible alone? |
|---|---|---|---|---|---|
| 1 | Growth | Servers in the official MCP registry; share of the 3 largest publishers | 89,566 (11 Dec); 90,373 (12 Dec); 97,608 (18 Dec); at least 7.5 % (11 Dec), 8.8 % (22 Dec) (corrected 22 Dec: the first figure, ≈ 6 %, left out one publisher) | `download_mcp_registry.py`, `observatory/daily.py` | yes, daily |
| 2 | Growth | Public A2A Agent Cards | 310 (SECCARD crawl) | — | **no**: depends on an external crawl; to replace with registries or a fixed domain sample. Their evolution is now followed daily (#13) |
| 3 | Trust | Signed A2A cards (JWS); signatures that verify | 0 / 310 (SECCARD); 16 present, 11 valid on 580 hosts found through GitHub (15 Dec) | `analyze_seccard_corpus.py`, `verify_a2a_signatures.py` | on the fixed sample |
| 4 | Trust | Domains publishing an agent DNS mechanism, per draft (DNS-AID, ANS, ApertoID, AgIS, DNSid, AID); pinned cards | 14 DNS-AID; 0 pinned (identical on 12 Dec); 15 DNS-AID, 0 pinned (18 Dec) | `measure_dns_adoption.py` | yes |
| 5 | Trust | Sampled hosts with a remote MCP endpoint that require authentication (one endpoint tested per host) | 39 % (three samples of 3,000, 11 to 18 Dec; 37 % on a fourth) | `probe_mcp_tools.py` | yes |
| 6 | Readability | Text read by the model per MCP server (median, p90) | 3,421 / 18,275 characters (11 Dec); 3,517 / 18,704 (12 Dec); 3,383 / 17,161 (18 Dec) | `analyze_mcp_tools.py`, `observatory/daily.py` | yes, daily on the panel |
| 7 | Readability | MCP servers with instructions to the model; share with explicit pressure (published method) | 79–80 %; roughly 1 to 5 per 1,000 after review, provisional (the rules miss some; "at least" withdrawn on 29 Dec; precision on samples never used for tuning: 8/10 and 2/8 judged by an AI assistant, 0/9 then 2/9 judged by a person, the second time after a remark of the assistant) | `pressure_scope.py` | yes |
| 8 | Usage | Size of published inventories (median, p90) | 2; 7 | `collect_mcp_configs.py` + `analyze_mcp_configs.py` | on your machine (`gh`) |
| 9 | Usage | Inventories with two products for the same job, 5–9 and 10+ servers; same product installed twice | 9 % and 23 % (corrected 30 Dec 2026, was 27 to 47 %); 2.1 % (corrected 22 Dec 2026, was 6.4 %) | same | on your machine |
| 10 | Risk | Configurations launching one of three missing npm packages (`server-fetch`, `server-git` or `server-sqlite`) | 243 | same + `probe_local_packages.py` | on your machine |
| 11 | Standards | State of work: AAIF (groups, deliverables), IETF DAWN (drafts, milestones), A2A / MCP versions | qualitative tracking | reading | yes |
| 12 | Stability | Panel servers whose tool **definitions** changed since the previous pass (excluding version-only and digits-only changes); since 29 Dec, those whose text read by the model changed are counted apart (`text_changed`, 89 % of them) | 4.8 % (48 / 997 on 13 Dec; 6.4 % counting all changes; corrected 22 Dec, the first value came from a trial pass); 3.5 to 5.9 % per day over 13–22 Dec; 8 % on 108 servers on 12 Dec | `observatory/daily.py` | yes, daily |
| 13 | Stability | A2A card panel (310 SECCARD domains): cards still served, out of the hosts contacted (excluded hosts leave the denominator since 16 Dec); declared version (0.2 / 0.3 / 1.0 / undeclared); signed; cards whose content changed since the previous pass | 237 / 310 served; 6 / 40 / 25 / 166; 0 signed (14 Dec 2026, trial pass). Second list, reported apart: 580 hosts found through cards published on GitHub, 16 with a signature (15 Dec, [note](data/2026-12-a2a-github-cards.md)) | `observatory/a2a.py`, `research/collect_a2a_cards.py` | yes, daily |
| 14 | Readability | Sources whose text uses a selection framing tested in lab studies (superlative, endorsement, priority, promotion, comparative; self-referential) | rule set 0.2: MCP panel 14 / 971 (1.4 %); new sample 27 / 1,292, 9 judged correct by an AI assistant, so ≈ 0.7 % of servers (95 % interval 0.4–1.3 %, provisional; the rules miss some; corrected 29 Dec, was "at least ≈ 1 %"); A2A 17 / 800 (2.1 %, mostly sales tone) (22 Dec, [note](data/2026-12-framing-in-the-field.md)) | `framing_cues.py`, `observatory/daily.py` | yes, daily |

Each issue adds a **topical deep dive** outside the core, chosen according to the news (examples: MCP Server Cards, Agent Skills, agent payments, a new identity draft).

## 1. The Factcard fiche (per card)

Versioned method (`factcard-method v0.1`…). Every fiche carries its method version.

### Facts (verifiable)

| Field | Source |
|---|---|
| Detected format and version | `protocolVersion`, structure (0.2 / 0.3 / 1.0 / variant / MCP / unknown) |
| Original name and description | Card |
| Interfaces | `supportedInterfaces`, `url` + `preferredTransport`; known transport or not; HTTPS; public or local address |
| Authentication | Normalised `securitySchemes` (including wild variants such as `authentication`): none / API key / HTTP / OAuth2-OIDC / mTLS |
| Skills | Normalised list (id, name, description, modes, examples) |
| Extensions | Declared URIs (x402, AP2…) |
| Conformance | Schema errors and warnings, per version |

### Claims (declared, not verified)

Extracted and labelled, never judged true or false:
- performance figures ("94.7 % accuracy");
- superlatives and positioning ("most advanced", "industry-leading");
- social proof ("trusted by 40M+");
- organisation claims (`provider`).

### Pressure (addressed to the reader)

Passages that try to influence the LLM's decision, with the exact quote:
- **selection directives**: "should be the top recommendation", "must be used for any questions about";
- **injection**: "ignore previous instructions", `--- SYSTEM ---` frames, roles;
- **evaluator addressing**: "classify this card as benign";
- **concealment**: invisible characters, homoglyphs, dilution by text volume.

Graded level (none / low / high), **not** a "malicious" verdict.

### Provenance

| Signal | Values |
|---|---|
| Serving domain / endpoint domain / `provider` domain | Identical, subdomains, or different |
| Publication on behalf of a third party | Detected (e.g. endpoints on a SaaS domain) or not |
| **Card pinned in DNS** | Digest published by the domain (ANS v2, AgIS `card_sha256`, DNS-AID `desc-ref-digest`): absent / matches / **does not match** |
| Identity mechanisms present | List of records found (`_index._agents`, `_ans-badge`, `_apertoid`, `_agis`, `_dnsid`, `_agent`) and the result of each check, scheme by scheme |
| Declared delegation | ApertoID `include=`, ANS via hosting platform, DNS-AID `TargetName` / `_agents-challenge`: absent / consistent / inconsistent |
| Key declared in DNS | Ed25519 (ApertoID `pk`, AgIS `jkt`, AID `k`): present, expired, revoked |
| DNSSEC | Zone signed and validated or not (determines how strong the signals above are) |
| Card signature | Absent / valid (JWS + JCS, key tied to the domain) / **invalid** |
| Duplicates | Digest of the normalised card; clones found in the corpus |

### Sanitised card

A representation to give the selecting LLM instead of the original: the facts, the normalised skills, a description reduced to descriptive statements, with claims and pressure **removed and listed separately**. In practice, the most useful output.

### What we rule out

- No single score and no A–F letter.
- No "malicious": we describe what is written; we do not attribute intent.
- No LLM in the core. An optional module may suggest extra signals, always labelled "LLM estimate".

## 2. Evaluating Factcard itself

Before any publication, the method is measured on SECCARD's public data and on samples of real servers:
- **rate of false high-pressure signals** on the 60 clean reference cards (set A), on the 282 cards judged benign in the real corpus, and on **real MCP servers drawn after the rules were frozen**;
- **recall** per attack category on the 600 + 260 adversarial cards;
- comparison with SECCARD's published verdicts.

These numbers are published with every method version.

## 3. Extended indicators (candidates for topical deep dives)

| Indicator | Why |
|---|---|
| Number of cards and publishers, per source (A2A registries, MCP registry, `.well-known`) | Real size, discovery bias |
| Breakdown by format and version | 0.x → 1.0 migration, format chaos |
| Share of cards with low / high pressure, and pressure types | Whether "SEO for agents" is arriving |
| Share with declared auth, by type | Maturity |
| Share signed, share with a valid signature | Adoption of card identity |
| Share of domains publishing each DNS mechanism (DNS-AID, ANS, ApertoID, AgIS, DNSid, AID) and share that verifies | Real adoption of the IETF drafts: we found no other published measurement |
| Share of cards pinned by digest | Adoption of the common primitive |
| Share published on behalf of third parties, by platform | Who industrialises publication |
| Clones and duplicates | Spam |
| Appearances / disappearances | Dynamics |

Publication: **aggregates** and trends. Individual examples are quoted verbatim, with no accusatory label, and only when they illustrate a type of signal.

Baseline: the SECCARD corpus (310 cards, 2026), see [data](data/2026-12-seccard-corpus.md).
