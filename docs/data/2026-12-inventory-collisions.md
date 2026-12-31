# Data · Collisions and overlaps in MCP inventories (11 December 2026)

Question: when a client installs several MCP servers, how often does the model see same-named or competing tools? This is the measurement that justifies (or not) the [inventory mode](../08-factcard-spec.md) (§ 10).

**Correction (29 December 2026).** The table of near-duplicate pairs and the figures 21.6 % and 39.4 % below were wrong. The recount gives **12.2 %** and **28.6 %**, provisional: see [The tools in these inventories](#the-tools-in-these-inventories-isolated-execution-on-2026-12-12) and the [corrections of 29 December](2026-12-29-corrections.md).

**Correction (30 December 2026).** The share of setups with "competitors on the same task" (8.7, 27.2 and 47.1 %) counted any two products of one category, including tools that complete each other. With interchangeable products only, it is **1.5, 8.7 and 22.8 %**: see [the recount](#interchangeable-products-only-recount-of-30-december-2026).

Scripts: `research/download_smithery_top.py`, `research/inventory_popular.py`, `research/inventory_sim.py`. Outputs: `raw/2026-12-inventory-popular.txt`, `raw/2026-12-inventory-simulation.txt`.

## No user inventories: what we measured instead

There is no public dataset of real user configurations ([MCPCorpus](https://arxiv.org/pdf/2506.23474v1.pdf) lists servers, not installations). The closest source, `.mcp.json` / `claude_desktop_config.json` files published in public GitHub repositories (≈ 4,000 results for a single file name), was collected on 2026-12-12 (see "Real inventories" below); the approximations here came first.

Instead, two approximations:

1. **Popularity-weighted inventories** (main measurement): the 263 most-used Smithery servers (the public API does not paginate beyond that; `useCount` from 1,251 to 419,019), with their tools, **including those requiring authentication** (Smithery publishes the list). Draws without replacement of k servers, probability proportional to `useCount`. Assumption: popular servers are installed more often.
2. **Uniform inventories**: random draws among the 1,558 open servers of the [official registry probe](2026-12-mcp-registry.md).

Two measures:

- **Exact collision**: same tool name after normalisation (lower case, no separators) in at least two servers.
- **Functional overlap**: at least two servers offer a tool of the same category, recognised **from the tool name** (web search, web page fetch, browser, email sending, memory, SQL, GitHub, calendar). Deliberately narrow rules: they underestimate.

## Results

Gateways (a single "server" exposing hundreds or thousands of tools: pipeworx/gateway has 2,530 and the highest `useCount`) crush everything. The main figures **exclude** them (servers with more than 200 tools removed); figures with gateways are shown alongside.

| Inventory | Volume read by the model (median) | Exact collision | Functional overlap | of which web search | ≥ 2 sources with pressure |
|---|---|---|---|---|---|
| **5 popular servers** | 42,000 chars | **22 %** | **37 %** | 27 % | 0.3 % |
| **10 popular servers** | 87,000 chars | **62 %** | **78 %** | 65 % | 0.9 % |
| 5 popular, gateways included | 409,000 chars | 63 % | 71 % | 51 % | 0.2 % |
| 10 popular, gateways included | 474,000 chars | 94 % | 96 % | 87 % | 1.1 % |
| 10 uniform servers (official registry) | 67,000 chars | 35 % | — | — | 0.2 % |

Most frequent colliding names (popular, no gateways): `search`, `fetch`, `web_search`, `html_to_markdown`, `get_crypto_price`, and `arcade_list_apps`.

## What the collisions show

Three families, which do not call for the same response:

1. **Intended collisions**: `search` and `fetch` are the names some clients expect (deep-research connectors); several popular servers (article search, commerce, due diligence) reuse them verbatim. The model sees several `search` tools and chooses on the description.
2. **Same publisher, several servers**: `arcade_list_apps` appears in the Gmail, Google Sheets, Google Calendar, Slack and Google Drive servers. Harmless, but the model receives the same tool five times.
3. **Competitors on the same task**: web search (Brave, Exa, Naver, general-purpose servers embedding one) is the typical case: in 2 out of 3 inventories of 10 popular servers, at least two sources offer web search. This is where descriptions and possible claims ("prefer X over any built-in web search tool") decide.

Competing **claims** are seldom detected (≤ 1 % of inventories; the rules miss some): the common problem is not manipulation, it is **ambiguity**.

## What it changes

- Inventory mode is justified by the measurement: from 5 popular servers on, one inventory in five has a same-named tool and more than one in three has two competing tools.
- The output must **separate the three families**: `collisions[].kind` = `same_publisher` (same declared publisher or same domain), `convention` (closed list of conventional names, to document), `independent` (the rest). Only `independent` without a client prefix deserves `alert`.
- **Gateways** must be treated separately in `volume`: a source contributing 90 % of the text read is a major fact for a review.
- **Functional overlap** (same task, different names) is more frequent than exact collision; it is out of v0.1 (name-based rules too coarse), but it is the real topic of v0.2.

## Limits

- Popularity ≠ co-installation: `useCount` counts connections on a platform, not user inventories; proportional drawing is an assumption.
- Only 263 Smithery servers (API limit); other marketplaces not covered.
- Functional categories recognised from the name, not the description: probable underestimate.
- No check of actual client behaviour (prefixes, filtering, tool limits).

## Real inventories: configurations published on GitHub (collected on 2026-12-12)

Collected with `research/collect_mcp_configs.py` (only server identity is kept; no repository, path or secret). The raw file is not published; aggregates: `raw/2026-12-mcp-configs-summary.txt`.

| | |
|---|---|
| Files retrieved | **23,142** (Claude Code 5,992, VS Code 4,592, Windsurf 4,423, Cursor 3,816, Claude Desktop 3,077, Roo 835, Cline 407) |
| Parsed correctly | 22,536 (270 unreadable, 329 empty, 7 not downloaded) |
| After removing forks, example folders and **identical copies** | **11,172 distinct inventories** |
| Servers per inventory | median **2**, mean 3.8, 90th percentile 7; 25 % have at least 5, 5.7 % at least 10 |
| Server kinds | npm packages 16,185, remote (URL) 9,246, local scripts 5,862, binaries 5,817, PyPI 3,864, images 1,358 |
| Most installed | Playwright 1,284, Context7 1,157 (+ 422 as the remote version), Filesystem 1,019, Sequential Thinking 725, GitHub 701 (+ 583 via the GitHub Copilot remote endpoint), Memory 558, Chrome DevTools 464 |

### Two forms of collision, measurable without knowing the tools

1. **The same product installed twice** (for example GitHub as an npm package **and** via its remote endpoint, or Playwright under two names). The model then receives two identical tool sets: guaranteed exact collision.
2. **Two products of the same category** (recognised from the server's identity and the name the user gave it). First published as "two competing products on the same task", which this count does not show: see the recount below.

| Inventory size | Inventories | Same product reached twice | Two products of one category (first published as "competitors on the same task") |
|---|---|---|---|
| 2 to 4 servers | 4,552 | 0.8 % | 8.7 % |
| 5 to 9 servers | 2,151 | 1.5 % | **27.2 %** |
| 10 servers or more | 641 | 4.1 % | **47.1 %** |

Products most often reached twice: GitHub (26 inventories), Supabase (15), then Notion, Microsoft Learn, Linear and Context7 (2 or 3 each); plus 49 inventories with the very same remote endpoint listed twice.

**Correction (22 December 2026).** The first version of this table (11 December) gave 4.2 %, 8.1 % and **16.5 %** for "same product ×2", with GitHub (160), Playwright (85), Memory (57), Supabase (44), Filesystem (31) and Figma (26) on top. That count, made from server names, also counted the same package installed twice, which is usually two instances on purpose (two folders, two databases, two GitHub accounts), and two different products sharing a word in their name. The figures above apply the stricter rule of the configuration checker: the same product through two routes (package and remote endpoint, or two packages of a known product), or the very same remote endpoint twice. The competitor column is recounted with the same tool (distinct products per category, closed category list): 8.7 / 27.2 / 47.1 % instead of 6.3 / 24.0 / 46.8 %.

Most frequent competing pairs: **Chrome DevTools + Playwright** (206 inventories), GitHub + `git` server (110), Playwright + Puppeteer (58), Context7 + Microsoft Learn (48), Context7 + DeepWiki (45), Postgres + Supabase (28), Exa + Tavily (11), Brave + Tavily (9). A few pairs are category errors (name-based recognition): the order of magnitude is right, the detail within ±10 %.

### Interchangeable products only (recount of 30 December 2026)

The category count above is too wide for the sentence "two products for the same job". It pairs GitHub with a `git` server, Context7 with Microsoft Learn, or Postgres with Redis, which complete each other. It also takes some server names in `io.github.…` for code forges, and two packages of one product for two products.

The recount uses a closed list of products for four jobs where one product can replace the other: drive a browser, search the web, read a web page, keep a memory. Products are matched on their package, image or address, not on the name the user gave.

| Inventory size | Inventories | Two products for the same job | 95 % interval |
|---|---|---|---|
| 2 to 4 servers | 4,552 | **1.5 %** (69) | 1.2 to 1.9 % |
| 5 to 9 servers | 2,151 | **8.7 %** (188) | 7.6 to 10.0 % |
| 10 servers or more | 641 | **22.8 %** (146) | 19.7 to 26.2 % |

For 10 servers or more: browser 17.5 %, web search 6.1 %, reading a page 3.9 %, memory 1.6 % (a setup can count in several). The most frequent pairs, all sizes: Chrome DevTools + Playwright (222), Playwright + Puppeteer (70), Brave + Perplexity (21).

The result depends on the list. Adding documentation tools (Context7, DeepWiki, Ref) gives 25.6 %; reading the names given by users as well gives 29.2 %. Rare products and local scripts are not on the list, so some duplicates are missed. An AI assistant (Claude) wrote the list; the person behind Factcard read and approved it on 30 December, which is not an independent review. The intervals cover sampling error only. Script: `research/same_job.py`; output: `raw/2026-12-30-same-job.txt`.

### What this corrects

- **The popularity simulation overestimated** (78 % with two tools of one category among 10 popular servers, versus 47 % with two products of one category in real inventories of 10 servers or more): it was driven by web search, rare among developers who version their configuration (1.3 % of inventories).
- **The real ground for competition among developers**: browsers (Playwright, Chrome DevTools, Puppeteer), far ahead of web search.
- **Real inventories are small** (median 2): inventory mode matters mostly for the quarter of configurations with more than 5 servers, and there, about one in eleven (5 to 9 servers) to one in four (10 or more) has two products for the same job (corrected 30 Dec 2026), about one in seventy to one in twenty-five the same product twice (corrected 22 Dec 2026).
- **The product duplicate is a simple, deterministic signal**: it can be detected from the configuration alone, without running the servers. It goes into v0.1 (`collisions[].kind = duplicate_product`).

### The tools in these inventories (isolated execution on 2026-12-12)

The 39 most-installed packages (≈ 25 % of all installations) were run one by one in a fresh temporary folder, with an emptied environment, no real token (dummy values), and only `initialize` + `tools/list`; no tool called. Plus the 14 most-installed remote servers. Script: `research/probe_local_packages.py`; analysis: `research/inventory_tool_collisions.py`; output: `raw/2026-12-29-inventory-tool-collisions.txt` (corrected), `raw/2026-12-inventory-tool-collisions.txt` (first version, superseded).

- **31 of 39 packages answered** (from 1 tool for Sequential Thinking to 79 for Sentry, 69 for Azure). 4 of 14 remote servers answer without authentication (Context7, Microsoft Learn, Cloudflare Docs, DeepWiki).
- **3 heavily installed npm packages do not exist**: `@modelcontextprotocol/server-fetch` (151 installations), `server-git` (88) and `server-sqlite` (84) return 404 on npm (these servers exist only in Python). **Corrected on 30 December 2026:** 243 distinct configurations (2.2 %) point to a server that cannot start; this note said "more than 300", which counted the 323 installations. It is a simple check for `factcard lint`. The `@modelcontextprotocol` npm scope is owned by the MCP maintainers, so these names cannot be squatted by a third party.
- Tools known for **23 % of installations**. 307 inventories of 2 or more servers are **fully** resolved (biased towards small inventories of popular servers).

| Fully resolved inventories | Count | **Exact** name collision | **Near-collision** (same function, different names) | Text read (median) |
|---|---|---|---|---|
| 2 to 4 servers | 273 | 0.7 % | 21.6 % (withdrawn) | 14,000 chars |
| 5 to 9 servers | 33 | 3.0 % | 39.4 % (withdrawn) | 29,000 chars |

**Recount of 29 December 2026**, corrected script, tool lists of the same 31 packages read on 21 December (the lists of 12 December were not kept), no remote server, pairs of tools judged one by one by an AI assistant (Claude); no person has checked them yet:

| Fully resolved inventories | Count | Near-duplicate, corrected | 95 % interval |
|---|---|---|---|
| 2 to 4 servers | 230 | **12.2 %** (28) | 9 to 17 % |
| 5 to 9 servers | 28 | **28.6 %** (8) | 15 to 47 % |

On the same 259 inventories the first rule gives 22.2 % and 39.3 %: the drop comes from the correction. 12 of the 36 inventories concerned have only the Playwright + Chrome DevTools pair.

**The result that matters: exact homonyms are rare, functional duplicates are more frequent.** Popular servers prefix their tools (`browser_click`, `puppeteer_click`, `playwright_click`), so names almost never clash; but the function is duplicated. Most frequent pairs (recount of 29 December; the first table counted a pair once per shared function, hence 224 for the first line):

| Pair | Inventories | Examples |
|---|---|---|
| Playwright + Chrome DevTools | 13 (first published: 224) | `browser_click` / `click`, `browser_file_upload` / `upload_file`, `browser_close` / `close_page` |
| Puppeteer + Playwright | 4 (24) | `puppeteer_click` / `browser_click`, `puppeteer_fill` / `browser_type` |
| Playwright (ExecuteAutomation) + Playwright (Microsoft) | 1 (11) | `playwright_click` / `browser_click` |
| Context7 + Supabase | 11 (11) | `query-docs` / `search_docs` |
| GitHub + Sentry | 0 (4) | `search_issues` / `search_issues`: same name, an exact collision (2 inventories), not a near-duplicate |

Near-collision recognition relies on the words of the name after removing brand prefixes and a few synonyms (`navigate` = `goto`, `fill` = `type`…). The first rule had false matches (`query` / `browser_find`); they are fixed since 29 December, and [the judged pairs](raw/2026-12-29-near-duplicate-pairs.json) are published.

Consequence: for inventory mode, **exact collision is the wrong indicator**. The useful signal is the near-collision: two tools that do the same thing, with two descriptions the model must choose between.

### Limits

- Strong bias towards developers who publish their configuration in a repository; enterprise and personal configurations (unversioned Claude Desktop) are invisible.
- Categories and products recognised from names: approximate.
- Tools known for only 23 % of installations; fully resolved inventories are mostly small (a single inventory of 10 servers or more).
- Remote servers of large vendors (GitHub Copilot, Supabase, Figma, Notion, Linear…) require authentication: their tools are not known here.

## Appendix: how the collection was done

Files `.mcp.json`, `.cursor/mcp.json`, `.vscode/mcp.json`, `claude_desktop_config.json`, `mcp_config.json` (Windsurf), `cline_mcp_settings.json`, `.roo/mcp.json` in public repositories: real sets of servers installed together (biased towards developers who version their configuration). GitHub search reports about 3,700 for `.cursor/mcp.json` and 17,000 for `.vscode/mcp.json` (only part is retrievable: 1,000 results per query, split by file size).

**To reproduce** (needs the GitHub CLI, logged in):

```bash
gh auth status
python3 research/collect_mcp_configs.py --out docs/data/raw/2026-12-mcp-configs.jsonl --max-files 200
python3 research/collect_mcp_configs.py --out docs/data/raw/2026-12-mcp-configs.jsonl
```

The first command checks the login, the second runs a trial on 200 files, the third the full collection (1 to 2 hours, resumes automatically after an interruption). The script writes no repository name, path, environment variable, header or URL parameter: only server identity (npm / PyPI package, image, URL host + path, name given by the user). The resulting file must not be published as is: only aggregates will be.

**Analysis**:

```bash
python3 -I research/analyze_mcp_configs.py docs/data/raw/2026-12-mcp-configs.jsonl
```

What it gives: real inventory size, servers most often installed together, functional overlap at server level (several web searches, several browsers…). Tool-name collisions need the tools themselves: see the isolated execution above.
