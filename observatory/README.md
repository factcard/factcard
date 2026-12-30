# Observatory daily archive

This folder records every day, without intervention, what models read on the MCP and A2A sides. It is the part of the observatory that cannot be caught up later: nobody can probe yesterday.

## What is measured

| Measurement | How | Cost |
|---|---|---|
| **Official MCP registry** | Changes since the previous pass (`updated_since`), applied to a sorted index with one line per server | ≈ 1 min |
| **Fixed panel of 1,000 open MCP servers** | `initialize` + `tools/list`, without authentication, without calling any tool; content stored once per version; day-over-day diff | ≈ 5 to 15 min |
| **Fixed panel of A2A card domains** | One `GET` of the public Agent Card (`/.well-known/agent-card.json`, then `agent.json` if missing); card stored once per version; day-over-day diff; declared version, signatures present **and verified** (key documents named by the card are fetched; needs `cryptography`, installed by the workflow; without it `signature_check` is `unavailable`), declared authentication, text volume, pressure (method 0.2.x). Code: `a2a.py`, `research/verify_a2a_signatures.py` | ≈ 1 min |

The panel was drawn at random on 2026-12-12 among the open servers of two random samples of the registry (method in `panel.json`). It is **frozen**: a server that disappears stays on the list, and its disappearance is a measurement.

The A2A panel (`a2a_panel.json`, started on 2026-12-14) holds every domain of the SECCARD "in the wild" corpus (arXiv 2611.18887, data CC BY 4.0): the domains that served a valid Agent Card in a crawl of 36.1 M domains. Also frozen. Other sources are added as separate, dated lists (`extra_lists`), reported apart under `a2a.lists` in `summary.jsonl`, so the first series stays comparable. Second list, added on 2026-12-15: `github-2026-12`, 580 hosts declared in A2A cards published on GitHub that served a card that day ([note](../docs/data/2026-12-a2a-github-cards.md)). Since 2026-12-17, each day's line also counts the servers (`panel.framing`) and cards (`a2a.framing`) whose text uses a selection framing tested in lab studies (`research/framing_cues.py`, method 0.1, [note](../docs/data/2026-12-framing-in-the-field.md)). If the A2A step fails, the MCP pass still completes and the day's line records the error under `a2a`.

## Files

| File | Content |
|---|---|
| `panel.json` | List of tracked servers and draw method |
| `a2a_panel.json` | List of tracked A2A card domains (SECCARD) and the id, date, method and size of each list added later |
| `a2a_lists/<id>.json` | Domains of the lists added later (private: not exported) |
| `optout.txt` | Hosts never contacted, on request or after three HTTP 403 in a row (names are private; the public copy only has totals) |
| `state/registry-index.tsv` | Current registry index (name, version, status, date, kind) |
| `state/last-run.json` | Resume point |
| `archive/summary.jsonl` | **One line of indicators per day**: basis for charts and the weekly note |
| `archive/registry/YYYY-MM-DD.json` | New servers, new versions, status changes, most active publishers |
| `archive/panel/changes/YYYY-MM-DD.json` | Servers whose tools changed (added, removed, modified, instructions), change in text read, pressure appearing (method 0.2.x), and the kind of change: `substantive`, `text_changed` and `definition_changed` tell whether the text the model reads or the rest of the definition differs; `numbers_only` (only digits differ: counters, dates) or `server_info_only` (only the version the server announces; not read as tool text) |
| `archive/panel/days/YYYY-MM-DD.json` | State of each panel server that day (content digest or error status) |
| `archive/panel/blobs/` | Content read by the model, once per version (addressed by SHA-256 digest) |
| `archive/a2a/days/`, `archive/a2a/changes/`, `archive/a2a/blobs/` | Same for A2A cards. `numbers_only` there also covers generated identifiers (runs of 8+ hex characters, such as per-request references) |

## Run

```bash
python3 -I observatory/daily.py run
```

The first pass rebuilds the full registry index (≈ 3 min). Later passes read only the changes.

Automatic (private lab repository only): `.github/workflows/daily-archive.yml`, every day at 04:17 UTC (main slot) with a backup slot at 15:43 UTC that does nothing if the day is already archived (GitHub delays or drops scheduled runs), commits the result here, then runs `scripts/export_public.py` and pushes the export to the public repository (the one factcard.dev is deployed from). The export step needs a **deploy key** with write access to the public repository only, stored in this repository's secret `PUBLIC_DEPLOY_KEY`; without it the step is skipped. The target is the variable `PUBLIC_REPO` (default `factcard/factcard`). Commits are made as "Factcard Observatory". At the start of each month, before the day's export, the public repository's state is tagged `snapshot-YYYY-MM` (the month just ended); the public repository's own workflow turns the tag into a release, which Zenodo archives with a DOI once the repository is public and enabled there. The export also writes the change feed (`feed.xml`, `feed.json`, built by `feed.py` from `summary.jsonl`; counts only).

## Rules

- **Read-only**: no tool or agent is called; explicit User-Agents `factcard-research/0.1 (read-only MCP tools/list; +https://factcard.dev/probing)` and, for A2A cards, `factcard-research/0.1 (read-only fetch of public agent cards; +https://factcard.dev/probing)`.
- **One call per day per panel server.** [PROBING.md](../PROBING.md) explains the approach; a host listed in `optout.txt` is never contacted again (recorded as `!opted_out`, counted apart from outages).
- **Blobs are text written by third parties.** They are not published until the question is settled; publications use `summary.jsonl` and the counts in the `changes` files.
- **No publisher named automatically** in a pressure signal: pressure appearances go to review.

## First pass (2026-12-12)

- Registry: full index of **90,392 servers** (≈ 1 min).
- Panel: **996 of 1,000 servers** answered; median of **3,409 characters** read by the model per server; ≈ 6 min in total.
- A second trial pass 30 minutes later (deleted afterwards): no content changed, one server down, one back. Diff computation and detection of added pressure were also checked on a fabricated case.

## Size

Compressed panel content (gzip, reproducible bytes): ≈ 6 MB on day one, then only changed content is added (≈ 8 % of servers per day per the 12/12 measurement, i.e. a few hundred KB). Registry index: ≈ 5 MB of sorted text, of which git only stores the changed lines. To watch; if the archive grows too much, move content to separate storage.

## First scheduled-style run (2026-12-13)

Launched manually from the Actions tab (the 04:17 UTC slot did not fire while Actions was disabled), 3 minutes. Registry: 91,261 servers (+869 new, 1,039 new versions, 23 deleted). Panel: 999 / 1,000 answered; **55 servers changed content**, of which **38 substantive**, 11 version-only, 6 digits-only; 117 tools added, 47 removed, 148 modified; no new pressure.
