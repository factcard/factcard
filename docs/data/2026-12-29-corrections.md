# Corrections of 29 December 2026

An outside review of our published figures found several errors. Each finding was reproduced before anything was changed. Previous values are kept below, in the notes concerned and in the repository history.

| Subject | Published | Corrected |
|---|---|---|
| Setups with a near-duplicate between Playwright and Chrome DevTools | 224 | **13** on a recount of 259 setups |
| Real setups offering the same function under two names, 2–4 servers | 21.6 % (59 / 273) | **12.2 %** (28 / 230; 95 % interval 9–17 %), provisional |
| Same, 5–9 servers | 39.4 % (13 / 33) | **28.6 %** (8 / 28; 95 % interval 15–47 %), provisional |
| SECCARD domains still serving a card, 29 December | 235 / 310 | **235 / 297** contacted, 13 excluded |
| Hosts found through GitHub still serving a card, 29 December | 561 / 580 | **561 / 579** contacted, 1 excluded |
| Panel servers answering, 29 December | 953 / 1,000 | **953 / 999** contacted, 1 excluded |
| MCP servers with explicit pressure | "at least 1 to 5 per 1,000" | **roughly 1 to 5 per 1,000**, provisional |
| MCP servers using a wording studied in the lab | "at least ≈ 1 %" | **≈ 0.7 %** (9 / 1,292; 95 % interval 0.4–1.3 %), provisional |
| "Tool text changed" | label | **"tool definitions changed"**, with the text counted apart |
| "52 % of remote MCP servers" | label | **52 % of sampled hosts**, one endpoint tested per host |

## What was wrong

- **Tool pairs were counted per shared function, not per setup.** Playwright and Chrome DevTools share fourteen functions, so one setup counted fourteen times. The script now counts each pair of servers once per setup.
- **Some near-duplicates were false.** The rule gave the same key to `query` (SQL) and `browser_find`, to `brave_web_search` and `browser_find`, and to `puppeteer_navigate` and `open_devtools`. It also counted identical names, although the figure was described as "under different names". The rule is fixed, and only pairs of tools judged to do the same thing now count ([list](raw/2026-12-29-near-duplicate-pairs.json)). An AI assistant (Claude) made these judgements and no person has checked them, so the figure stays off the home page for now.
- **The recount covers a slightly different set.** The tool lists of 12 December were not kept. The recount uses lists of the same 31 packages read on 21 December, without the remote servers: 259 fully resolved setups instead of 307. On this set the old rule gives 22.2 % and 39.3 %, close to what was published, so the drop comes from the correction and not from the set. Of the 36 setups with a near-duplicate, 12 have only the Playwright and Chrome DevTools pair ([output](raw/2026-12-29-inventory-tool-collisions.txt)).
- **Excluded hosts were in the denominator of availability figures**, although we promise never to count them as down. All 15 were excluded automatically after three HTTP 403 responses in a row; none made a request. The change matters from 16 December for A2A cards and from 20 December for the MCP panel.
- **"Tool text changed" compared the full definition of each tool**, schemas included. Recomputed from the archive, 724 of the 810 changes counted from 13 to 29 December (89 %) touch the text the model reads; 86 touch only the rest of the definition. `summary.jsonl` now has `text_changed` and `definition_only_changed`; the older fields are unchanged.
- **"At least" was not supported.** Our rules miss some texts, so the count is a minimum for the sample. It is not a minimum for all servers, because a sample can also overstate a share. The intervals above cover sampling error only, not labelling errors.
- **The first human review was not on the home page.** A person first judged 0 of 9 pressure flags correct, then 2 of 9 after the AI assistant pointed out similar passages. That review was not independent.

## Added the same day

- The home page said that a review at install time "goes stale within weeks", without showing it. We counted the distinct servers of the panel that changed their tool definitions at least once: **19 % in 7 days** (183 of 949) and **29 % in 14 days** (280 of 951; 95 % interval 27–32 %). Most servers did not change, and the most active 10 % made 65 % of the changes over 14 days. Only servers answering on both the first and the last day are counted: 44 were lost over 14 days ([output](raw/2026-12-29-panel-distinct-changes.txt)).

## Added on 30 December 2026

- **Setups with two products for the same job: 23 %, not 47 %** (10 servers or more), and 9 %, not 27 % (5 to 9 servers). The first count took any two products of one category, including tools that complete each other, such as GitHub and a `git` server. The new one keeps only products that can replace each other, from a closed list written by an AI assistant (Claude) and read by the person behind Factcard on 30 December. Wider lists give up to 29 % ([recount](2026-12-inventory-collisions.md#interchangeable-products-only-recount-of-30-december-2026)).
- **Configurations launching one of three missing npm packages (`server-fetch`, `server-git`, `server-sqlite`): 243, not 323.** The count covers these three names only. The indicator table gave 323 configurations. That is the number of installations of the three packages; a configuration that launches two of them was counted twice. Recounted on the same 11,172 distinct configurations, 243 (2.2 %) launch at least one.

## Known, not corrected yet

- Passes are not exactly one day apart: 11 to 33 hours so far. Shares of changed servers are per pass, not per 24 hours.
- The share of distinct servers that change over a month is not known yet: the series is too short until 11 January.
- The median text of the panel may rise because servers with short texts disappear.
