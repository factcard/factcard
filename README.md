# Factcard

**Know what your model reads.**

Before an AI model picks a tool or delegates to another agent, it reads text written by third parties: MCP tool descriptions and server instructions, A2A Agent Cards. This repository measures that text: how much there is, what it claims, who can prove they wrote it, and what happens when several sources compete for the same task.

It is an independent, non-commercial observatory. The scripts behind every figure are in `research/` and `observatory/`; the third-party text and client configurations they collect are not published.

## Baseline (December 2026)

| Indicator | Value | Source |
|---|---|---|
| Public A2A Agent Cards found in a 36.1 M-domain crawl | 310 | SECCARD corpus |
| Of which cryptographically signed | 0 | SECCARD corpus |
| Hosts serving a card, found through cards published on GitHub | 580 (16 with a signature, 11 of which verify: [signatures](docs/data/2026-12-a2a-signatures.md)) | [A2A cards on GitHub](docs/data/2026-12-a2a-github-cards.md) |
| For scale: sites serving a card in HTTP Archive, November 2026 (another method and population) | 4,856 of 14.8 M | [HTTP Archive forum](https://discuss.httparchive.org/t/agentic-commerce-on-14-8m-sites-ucp-is-a-platform-switch-web-bot-auth-barely-exists-yet/3135) |
| Card domains publishing an agent DNS record (DNS-AID, ANS, ApertoID…) | 15 of 310 DNS-AID (18 Dec), none pinning the card | [DNS adoption](docs/data/2026-12-dns-adoption.md) |
| Servers in the official MCP registry | 97,608 on 18 Dec (≈ 1,200 more per day) | [MCP registry](docs/data/2026-12-mcp-registry.md) |
| Sampled hosts with a remote MCP endpoint answering `tools/list` without authentication | 52 to 54 % | four samples of 3,000 hosts, one endpoint per host |
| Text a model reads per open MCP server (median) | ≈ 3,400 characters | same |
| Servers sending instructions to the model | ≈ 80 % | same |
| Servers with explicit pressure on the model, confirmed on review | roughly 1 to 5 per 1,000 (provisional; the rules miss some; five samples; the first four reviewed by an AI assistant; on the last a person judged 0 of 9 flags correct, then 2 of 9 after a remark of the assistant) | [calibration](docs/data/2026-12-pressure-calibration.md) |
| Open MCP servers with both a product tool and a buying tool | 37 of 2,263 | [agent commerce](docs/data/2026-12-agent-commerce.md) |
| Servers whose tools changed within 24 h | 8 % | 108 servers seen twice |
| Real MCP configurations with two products for the same job | 9 % (5–9 servers), 23 % (10 or more); corrected 30 December, was 27 % and 47 % | [inventories](docs/data/2026-12-inventory-collisions.md), 11,172 configurations |

Corrected figures: [corrections of 29 December 2026](docs/data/2026-12-29-corrections.md).

Full indicator definitions: [docs/03-signals.md](docs/03-signals.md).

## What is in this repository

| Path | Content |
|---|---|
| `docs/data/` | One note per measurement: method, results, limits |
| `docs/data/raw/` | Aggregated outputs of the scripts (no raw third-party text) |
| `docs/08-factcard-spec.md`, `spec/` | Draft specification of the Factcard fiche (facts, claims, pressure, diff, inventory) |
| `research/` | Measurement scripts, Python standard library only (except the signature check, which needs `cryptography`) |
| `observatory/` | Daily archive code, fixed panels (MCP servers, A2A cards), opt-out totals, daily indicator series (`archive/summary.jsonl`) |

## Principles

- **Measure, don't judge.** No scores, no rankings of named publishers. Quotations are verbatim; authors of text addressed to the model are not named.
- **Publish error rates.** Detection rules are evaluated on samples they were not tuned on; that is the figure reported.
- **Neutral on technology.** The same grid for every protocol and every draft standard.
- **Read-only probing, with an opt-out.** See [PROBING.md](PROBING.md).

## Credits

A2A card corpus and adversarial sets: SECCARD, CC BY 4.0: M. A. Guirao Aguilera, S. Misra and E. López-Morales, "We Have All the Cards: Securing Agent Cards at the Operational Trust Boundary of the Agent2Agent Protocol", in Proceedings of the Workshop on Agentic AI in Offensive and Defensive Cyber Operations (AIDC '26), co-located with ACSAC '26, December 2026, arXiv 2611.18887; dataset, benchmark and code at https://github.com/cps-sec/seccard. MCP data: the official MCP registry and public MCP servers.

## MCP server

The observatory's data is also available to AI assistants as a remote MCP server: `https://factcard.dev/mcp` (Streamable HTTP, read-only, no account, no state). Server Card: `https://factcard.dev/mcp/server-card`. Registry name: `dev.factcard/observatory` ([server.json](server.json)).

| Tool | Returns |
|---|---|
| `get_latest_indicators` | The indicators of one day (default: the latest pass) |
| `get_indicator_history` | One row per day with the main indicators |
| `get_recent_changes` | The latest entries of the change feed |
| `list_measurement_notes`, `get_measurement_note` | The measurement notes: method, sample, results, error rates, limits |

It serves the same public files as the site (code: [worker.js](worker.js)) and calls no other host. Usage is counted without personal data: kind of call, tool name and client software name, kept for three months; no IP address and no request content. Its own tool descriptions pass the observatory's pressure and selection-framing rules with no flag.

## Follow and cite

- **Change feed**: [feed.xml](https://factcard.dev/feed.xml) (Atom) or [feed.json](https://factcard.dev/feed.json) (JSON Feed), one entry per daily pass, notable changes first. Counts only; rebuilt from `observatory/archive/summary.jsonl` by `observatory/feed.py`.
- **Monthly snapshots**: at the start of each month the previous month is tagged `snapshot-YYYY-MM` and published as a release; each release is archived on Zenodo with its own DOI. Cite the snapshot you used ([CITATION.cff](CITATION.cff)). December 2026: [10.5281/zenodo.25867221](https://doi.org/10.5281/zenodo.25867221).

## Licence

Code: MIT ([LICENSE](LICENSE)). Documentation and data: CC BY 4.0 ([LICENSE-data.md](LICENSE-data.md)).
