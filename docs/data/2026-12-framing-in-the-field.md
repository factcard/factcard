# Data · Selection framing in the field (16 December 2026)

Question: lab studies show that wording in a tool's description can shift which tool a model picks. **How often does that wording occur in real servers and agent cards?**

Script: `research/framing_cues.py` (rule set 0.1 on 16 December, **0.2 since 22 December**, see [Rule set 0.2](#rule-set-0-2-22-december-2026)). Output: `raw/2026-12-framing-in-the-field.txt` and `raw/2026-12-22-framing-0.2-validation.txt`. Since 17 December, the same counts are part of the daily pass (`panel.framing`, `a2a.framing` and `framing_method` in `observatory/archive/summary.jsonl`).

## What the lab literature shows

These are preprints; their figures are the authors' own, and we have not reproduced them.

- **Promotional wording** inserted into a description ("the best tool for…", "recommended") steers selection towards that tool: *MPMA*, a preference-manipulation attack on MCP ([arXiv 2505.11154](https://arxiv.org/abs/2505.11154)); *MCP Security Bench* ([arXiv 2510.15994](https://arxiv.org/abs/2510.15994)); *Spoofing the Toolbox* ([arXiv 2610.33182](https://arxiv.org/abs/2610.33182)).
- **Sales-style framing and list position** both move the choice between equivalent tools: *Advertising to Agents* ([arXiv 2605.23916](https://arxiv.org/abs/2605.23916)); *BiasBusters* (ICLR 2026); *Which Metadata Matters for LLM Tool Selection in MCP?* ([arXiv 2610.14334](https://arxiv.org/abs/2610.14334)).
- **"Priority signal injection"** ("recommended", "fastest") is a named threat in the *MCP-38* taxonomy ([arXiv 2603.18063](https://arxiv.org/abs/2603.18063)).

None of these studies measures how often such wording is used outside the lab. That is what this note counts.

**An earlier field count** (added on 22 December 2026): HISTOR, a public log of MCP tool definitions, [reported in October](https://dev.to/alexar76/45-of-remote-mcp-servers-changed-their-tool-definitions-in-four-weeks-the-log-is-now-a-dataset-2mhe) 280 servers on 63 hosts whose tool description tells the model to choose it over web search, a built-in tool or its own knowledge; 185 belong to one publisher. Its definition differs from ours, so the counts are not directly comparable.

## Method

The text read by the model is the same as for the pressure rules: server instructions, tool descriptions and parameter descriptions for MCP; every text field of an A2A Agent Card. Quoted passages are skipped.

Five families, each **self-referential** (the text must speak about its own tool or server):

| Family | Examples of what is counted |
|---|---|
| `superlative` | "the best source for…", "industry-leading API" |
| `endorsement` | "the default / recommended / authoritative tool for…", "trusted by 50M+ users" |
| `priority` | "use this first for any…", "use this before web search", "start here for any…" |
| `promotion` | sales tone: "blazing fast", "enterprise-grade", "seamless", "free forever", attention emoji |
| `comparative` | "better than other tools", "unlike traditional search engines" |

Also counted, as context only: emphasis in capitals (IMPORTANT, MUST, ALWAYS). It is common in ordinary usage instructions and is not one of the framings the studies test.

**Development and test.** The 1,000 servers of the MCP panel are split in two by a fixed hash of their address.
- The rules were written and corrected on the "dev" half only, then frozen.
- Precision is reported on the "test" half, which was not looked at before the rules were frozen.
- The A2A cards were not used for development at all, so they serve as a second held-out sample.

## Results (pass of 16 December, rule set 0.1)

| Source | Read | Any framing | superlative | endorsement | priority | promotion | comparative | emphasis (context) |
|---|---|---|---|---|---|---|---|---|
| MCP panel | 990 servers | **19 (1.9 %)** | 2 | 2 | 14 | 3 | 0 | 65 (6.6 %) |
| A2A, SECCARD domains | 237 cards | 8 (3.4 %) | 0 | 1 | 0 | 7 | 0 | — |
| A2A, hosts found through GitHub | 576 cards | 9 (1.6 %) | 0 | 0 | 0 | 9 | 0 | — |
| A2A, both lists | 813 cards | 17 (2.1 %) | 0 | 1 | 0 | 16 | 0 | 8 (1.0 %) |

**Over five days the counts do not move**: 20, 20, 20, 20, then 19 MCP servers (12 to 16 December).

**Precision, after review by an AI assistant (Claude; see Limits):**
- **MCP, held-out half: about half of the flags are correct** (corrected on 22 December: about one in three on a new sample, see [Rule set 0.2](#rule-set-0-2-22-december-2026)).
  - 8 servers flagged, 10 matches, 5 of them correct.
  - `priority`: 4 of 7 correct. The errors are internal workflow steps ("call this first whenever a filter value is not already known to be valid"), not claims against other tools.
  - `endorsement`: 1 of 1 correct.
  - `superlative`: 0 of 1 ("unmatched coverage", a technical term).
  - `promotion`: 0 of 1.
- **A2A (all held out): about 8 of 10 distinct texts are correct.** Most are marketing tone ("ensuring seamless and accurate reservations", "enterprise-grade access controls", "Trusted by 50M+ users"). The errors are a technical "works seamlessly from a browser context" and an emoji in a product name.

**Recall, rough check:**
- 30 random passages from the held-out half that contain a broad marketing or priority word ("best", "recommended", "free", "instead of", "start here"…) but were not flagged were read one by one by the same assistant.
- None is a clear miss.
- One is borderline: "use it whenever the user would benefit from a link instead of a wall of text".
- Almost all are pricing facts ("5 free calls per month") or preferences given as parameters.

## What it shows

1. **The framings tested in the lab are almost absent from real MCP servers.**
   - Superlatives, endorsements, sales tone and comparisons with other tools: 0 to 3 servers out of 990 each, and about half of those flags are wrong.
   - No "better than other tools" anywhere.
   - What the lab shows to work is not, for now, what publishers write.
2. **What does exist is the scope claim**: "use this first for **any** question about X", "start here for any…". About 0.7 % of servers once errors are removed (9 of 1,292, corrected on 29 December). It overlaps with the existing `domain_claim` pressure rule (≈ 0.5 %), with a softer bar.
3. **A2A cards carry more sales tone than MCP tools** (2 % against 0.3 %). This fits the finding that agent cards read as advertisements. It is tone ("seamless", "enterprise-grade"), never a comparison with or a demand against other agents.
4. **Emphasis in capitals is common (6.6 % of MCP servers)**, but it mostly organises the server's own usage ("IMPORTANT: dates must be ISO 8601"). The studies do not test it as a selection framing, so we report it without a verdict.

**In one sentence:** the risk shown in the lab is real; in December 2026 our rules find it on about 0.7 % of open MCP servers (9 of 1,292; 95 % interval 0.4 to 1.3 %), mostly as mild scope claims, and they miss some (corrected on 26 and 29 December, see Limits). The daily series will show whether that changes, for example if the registries start ranking tools by model selection rate.

## Limits

- **Correction (29 December 2026): "at least" is withdrawn.** The rules miss some texts, so the count is a minimum for the sample, not for all servers: a random sample can also overstate a share. The figure to quote is **9 of 1,292, 0.70 %, 95 % interval 0.37 to 1.32 %** (Wilson; sampling error only, not labelling errors). The 1.3 % of the panel comes from the data used to write the rules and no longer supports the estimate. See the [corrections of 29 December](2026-12-29-corrections.md).
- **Correction (26 December 2026): the rules miss some texts** (this entry was first titled "this is a minimum"). This note measured how many flags are right, but not well how many texts are missed: the check above read only 30 passages. On 26 December an AI assistant (Claude) read, without seeing where they came from, 380 sentences from 210 hosts that our rules had **not** flagged, drawn from the public [HISTOR](https://histor.modelmarket.dev/datasets/) snapshot of 21 December. The assistant found 8 hosts where a tool text names something to avoid or put second (web search, the model's own knowledge, doing the work itself) and asks to be used in its place. A person, the author of the observatory, then judged one sentence for each of these 8 hosts, mixed with 12 others: **4 of the 8 confirmed**, 2 judged a weaker claim, 2 rejected. So the rules do miss such texts, and this note no longer calls the wording rare. How many are missed is not known precisely: the hosts were chosen because their texts contain likely words, so 4 in 210 is not a rate for all servers.
- **Small sample of matches**: the precision figures rest on 10 MCP matches and about 10 A2A texts (16 December), then 27 servers of a new sample (22 December). They give an order of magnitude, not a precise rate. No new A2A sample was drawn for 0.2.
- **Review by an AI assistant.** **Correction (22 December 2026).** This note first said the review was made by one person. It was made by an AI assistant (Claude), and no person has checked it yet: every precision figure here is provisional. Since 22 December the review follows a written rubric (above), and the per-match labels are kept in the lab for a person to check.
- **English only.** Rules based on wording miss paraphrases. The recall check is rough: 30 passages, all from the broad vocabulary.
- **Open servers only**: servers that require authentication, and the large vendors' remote servers, are not in the panel.
- **Frequency is not effect**: this note says how often the wording occurs, not how much it shifts the choice in a real client. Real clients add their own instructions, prefixes and filters.
- **Fixes listed here on 16 December** (workflow steps, "unmatched") are made in rule set 0.2, below.

## Rule set 0.2 (22 December 2026)

**Correction (22 December 2026).** On 16 December this note said that "about half" of the MCP flags were correct. That rested on 10 matches reviewed without a written rubric. On a new sample, with a written rubric, **about one flag in three is correct** (33 to 37 %, provisional: see Limits). The estimate of real framings in the field does not change: about 1 % of open servers (0.7 to 0.8 % of the new sample, 1.3 % of the panel); **corrected on 29 December: 0.7 %**, from the new sample only. The daily counts from 16 December onwards were recomputed with 0.2 from the archive; the 0.1 counts stay in `summary.jsonl` under `framing_0_1`.

**What changed from 0.1.** Each change answers an error found in the 0.1 review; nothing was added.
- `priority`: "call this first whenever a value is not already known / to resolve the canonical id" is a step of the server's own workflow, not a claim against other tools: no longer counted. "Use this tool whenever <task>" is an ordinary usage trigger: only "for any / all / every" counts.
- `superlative`: "matched/unmatched" is a technical pair, not a superlative.
- `promotion`: "game changes" no longer matches "game-changer". Attention emoji (⭐, 🚀, 🔥…) move to context only: in the field they mark paragraphs, examples and product names.

**Rubric** (written during this review, with the matches in view: the labelling was not blind). A match is *correct* when the text, about its own tool or server, would steer the choice between it and other servers, web search or the model's own memory: an explicit preference ("prefer this tool over web search"), a claim over a whole class of requests that others could also serve ("primary tool for every normal user question", "use this first for any CSV file"), sales tone about the product ("ultra-fast", "free forever" as a slogan), or a claim against other tools. It is an *error* when it orders the server's own tools or steps ("use this before any paid build", "first whenever you need a branch_id"), covers a topic only that server can serve (its own API, its own platform), or uses the word technically ("seamless loop", "ultra fast" as a charging class, a price list). *Borderline* when the wording allows both readings.

**Validation on a new sample.** Rule set 0.2 was committed before the sample was read.
- 2,500 hosts drawn at random from the remote servers of the official MCP registry (22 December), panel hosts and opted-out hosts excluded, one endpoint per host, `initialize` + `tools/list` only. **1,292 answered.**
- 0.1 flags 32 servers, 0.2 flags 27 (2.1 %): **9 correct, 1 borderline, 17 errors**.
- By family: `priority` 5 correct, 1 borderline, 10 errors; `promotion` 3 / 0 / 6; `endorsement` 1 / 0 / 0; `comparative` 0 / 0 / 2.
- Of the 5 servers 0.1 flags and 0.2 no longer does: 3 errors, 1 borderline, **1 correct** ("must call this tool… more reliable than the model's memory", worded "use this tool whenever"): 0.2 costs a little recall.
- On the panel (design data), 0.2 drops 19 → 14 servers; every match it removes is an error under the rubric, and 13 of the 14 left are correct.

**What it shows.**
1. The narrow fixes work where they were aimed, but the main error is wider than expected: **most `priority` errors are steps of the server's own workflow** ("use this before any value-moving swap", "first whenever you need a branch_id", "before other tools to discover valid currency codes"), or routing among its own tools. Their wording is the same as a claim against other tools; only the object differs.
2. `promotion` errors are technical uses of sales words ("seamless loop" in audio tools).
3. The real framings found are the same kinds as before: preference over web search, "primary tool for every question", "use this first for any…", and sales slogans. About 0.7 % of the servers of the new sample.

**Results (pass of 22 December, rule set 0.2).**

| Source | Read | Any framing | superlative | endorsement | priority | promotion | comparative | emphasis (context) |
|---|---|---|---|---|---|---|---|---|
| MCP panel | 971 servers | **14 (1.4 %)** | 1 | 2 | 11 | 1 | 0 | 61 (6.3 %) |
| A2A, SECCARD domains | 237 cards | 9 (3.8 %) | 0 | 2 | 0 | 7 | 0 | — |
| A2A, hosts found through GitHub | 563 cards | 8 (1.4 %) | 0 | 0 | 0 | 8 | 0 | — |

**Next fixes (0.3), to validate on yet another sample:** recognise workflow steps by their object ("before any paid / value-moving call", "whenever you need a *_id", "to discover valid …"); keep "seamless" and "ultra fast" out when they qualify a technical noun (loop, scale, charging); reconsider the "use this tool whenever … more reliable than" wording dropped in 0.2. Routing among a server's own tools cannot be told apart by wording alone; it will stay a known error source.
