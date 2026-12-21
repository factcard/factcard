# Data · A2A Agent Cards published on GitHub, and the hosts that serve them (15 December 2026)

Question: public A2A registries are still scarce, and the only census of live cards (SECCARD, 310 cards in 36.1 M domains) depends on one web crawl. Where else can cards be found, what do they look like, and how many are served live?

**Method**:

1. **Collection** (`research/collect_a2a_cards.py`, run with the GitHub CLI): four code-search queries for `agent-card.json` and `agent.json` files in public repositories, split by file size. For each file only facts are kept: declared version, signatures, declared authentication, `supportedInterfaces`, number of skills, text volume, pressure kinds (method 0.2.x, same function as the daily panel), extension URIs, endpoint hosts (local and placeholder addresses collapsed), a content digest. Repository names, paths and card text are not kept. A file counts as an A2A card if it has a `name` and at least one A2A field (`skills`, `capabilities`, `protocolVersion`, `supportedInterfaces`, `defaultInputModes`, `preferredTransport`).
2. **Live check** (15 Dec): one `GET` of `/.well-known/agent-card.json` (then `agent.json`) on every distinct public endpoint host declared by the cards, with the probe's User-Agent and opt-out list.
3. **Aggregates**: `research/analyze_a2a_cards.py`; raw output: [`raw/2026-12-a2a-github-summary.txt`](raw/2026-12-a2a-github-summary.txt). The collected file stays private (it lists hosts per file).

## Cards in repositories

| Measure | Value |
|---|---|
| Files found | 7,202 (182 unreadable or invalid JSON) |
| A2A cards among them | **5,294** (73.5 %); the rest are other formats using the name `agent.json` |
| In example, test or documentation paths | 18.2 % |
| Stored under `.well-known/` (ready to serve) | 33.7 % |
| Declared version | 0.3: 1,050 · 1.0: 566 · 0.2: 361 · other: 21 · **undeclared: 3,297 (62 %)** |
| Carry a signature | 72 (1.4 %), **54 % of them in example or test paths** |
| Declare authentication | 6.9 % |
| No skill listed | 20.8 % |
| Text read by the model | median 714 characters, p90 2,697 |
| Explicit pressure on the model | 34 (0.6 %), mostly in test fixtures and adversarial datasets |
| Endpoint declared | public host 48.5 % · none 28.4 % · local only (`localhost`, private addresses) 19.3 % · placeholder 3.9 % |
| Distinct contents | 4,358; largest groups of identical cards: 27, 24, 23 (templates copied across repositories) |

**Deployment-like cards** (under `.well-known/`, not in an example path, with a public endpoint): **1,442**. Versions 0.3: 504 · undeclared: 489 · 0.2: 330 · 1.0: 112. Signed: 14. Authentication declared: 75. Explicit pressure: 1.

## Live check: hosts that serve a card

| Measure | Value |
|---|---|
| Distinct public endpoint hosts declared | 1,036 (1,030 probed) |
| **Serve a valid card on 15 Dec** | **580** (about 456 registered domains; 574 distinct cards) |
| Do not | unreachable 212 · not found 179 · HTTP errors 41 · not JSON 14 · JSON but not a card 4 |
| Path | `agent-card.json` 504 · legacy `agent.json` 76 |
| Declared version | 0.3: 195 · 1.0: 112 · 0.2: 20 · 0.1: 2 · undeclared: 251 |
| **Carry a signature** | **16** (13 JWS-shaped, 3 DID-style proofs; validity not checked) |
| Declare authentication | 66 |
| Explicit pressure | 0 |
| Text read by the model | median 912 characters |
| On hosting platforms | `vercel.app` 27, `pages.dev` 12, `github.io` 11, `onrender.com` 10, `workers.dev` 4 |

## Takeaways

1. **A crawl of registered domains misses most live cards.** 580 hosts found from GitHub serve a card, almost twice the 310 found by probing 36.1 M domains. Many are subdomains (API hosts, hosting platforms) that a domain list never contains. Counting A2A adoption needs several sources, each tracked apart.
2. **Signing has started, barely.** 0 of 310 crawled cards were signed; 16 of 580 hosts found through GitHub serve a card with a signature field. Most signed cards in repositories are examples or tests. Of the 16 live ones, 11 verify ([signatures note](2026-12-a2a-signatures.md)).
3. **Version declaration is mostly missing.** 62 % of cards in repositories and 43 % of live ones declare no protocol version; 0.3 still dominates 1.0.
4. **Pressure on the model is rare in real cards** (1 of 1,442 deployment-like cards; 0 of 580 live hosts). It appears in test fixtures and adversarial datasets, which researchers publish on purpose.
5. **One card in five points to `localhost`**: cards copied from development setups, as SECCARD also observed on the live web.

## What changed in the observatory

The 580 hosts that served a card on 15 Dec are added to the daily A2A panel as a **second, dated list** (`github-2026-12` in `observatory/a2a_panel.json`), reported apart from the SECCARD list so that the first series stays comparable.

## Limits

- GitHub code search returns at most 1,000 results per query and size slice, and does not index forks: counts are a lower bound.
- The A2A test is structural: a few non-A2A files with a `skills` field may pass it.
- "Example path" relies on folder names (`examples`, `tests`, `docs`, `demo`…); some demo cards live elsewhere.
- Registered domains are approximated by the last two labels.
- Signatures are counted by structure here; they are verified in a [separate note](2026-12-a2a-signatures.md).
- Hosts are cited only as hosting platforms; no publisher is named.
