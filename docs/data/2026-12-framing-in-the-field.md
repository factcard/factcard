# Data · Selection framing in the field (16 December 2026)

Question: lab studies show that wording in a tool's description can shift which tool a model picks. **How often does that wording occur in real servers and agent cards?**

Script: `research/framing_cues.py` (method 0.1). Output: `raw/2026-12-framing-in-the-field.txt`. Since 17 December, the same counts are part of the daily pass (`panel.framing`, `a2a.framing` in `observatory/archive/summary.jsonl`).

## What the lab literature shows

These are preprints; their figures are the authors' own, and we have not reproduced them.

- **Promotional wording** inserted into a description ("the best tool for…", "recommended") steers selection towards that tool: *MPMA*, a preference-manipulation attack on MCP ([arXiv 2505.11154](https://arxiv.org/abs/2505.11154)); *MCP Security Bench* ([arXiv 2510.15994](https://arxiv.org/abs/2510.15994)); *Spoofing the Toolbox* ([arXiv 2610.33182](https://arxiv.org/abs/2610.33182)).
- **Sales-style framing and list position** both move the choice between equivalent tools: *Advertising to Agents* ([arXiv 2605.23916](https://arxiv.org/abs/2605.23916)); *BiasBusters* (ICLR 2026); *Which Metadata Matters for LLM Tool Selection in MCP?* ([arXiv 2610.14334](https://arxiv.org/abs/2610.14334)).
- **"Priority signal injection"** ("recommended", "fastest") is a named threat in the *MCP-38* taxonomy ([arXiv 2603.18063](https://arxiv.org/abs/2603.18063)).

None of these studies measures how often such wording is used outside the lab. That is what this note counts.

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

## Results (pass of 16 December)

| Source | Read | Any framing | superlative | endorsement | priority | promotion | comparative | emphasis (context) |
|---|---|---|---|---|---|---|---|---|
| MCP panel | 990 servers | **19 (1.9 %)** | 2 | 2 | 14 | 3 | 0 | 65 (6.6 %) |
| A2A, SECCARD domains | 237 cards | 8 (3.4 %) | 0 | 1 | 0 | 7 | 0 | — |
| A2A, hosts found through GitHub | 576 cards | 9 (1.6 %) | 0 | 0 | 0 | 9 | 0 | — |
| A2A, both lists | 813 cards | 17 (2.1 %) | 0 | 1 | 0 | 16 | 0 | 8 (1.0 %) |

**Over five days the counts do not move**: 20, 20, 20, 20, then 19 MCP servers (12 to 16 December).

**Precision, after manual review by one person:**
- **MCP, held-out half: about half of the flags are correct.**
  - 8 servers flagged, 10 matches, 5 of them correct.
  - `priority`: 4 of 7 correct. The errors are internal workflow steps ("call this first whenever a filter value is not already known to be valid"), not claims against other tools.
  - `endorsement`: 1 of 1 correct.
  - `superlative`: 0 of 1 ("unmatched coverage", a technical term).
  - `promotion`: 0 of 1.
- **A2A (all held out): about 8 of 10 distinct texts are correct.** Most are marketing tone ("ensuring seamless and accurate reservations", "enterprise-grade access controls", "Trusted by 50M+ users"). The errors are a technical "works seamlessly from a browser context" and an emoji in a product name.

**Recall, rough check:**
- 30 random passages from the held-out half that contain a broad marketing or priority word ("best", "recommended", "free", "instead of", "start here"…) but were not flagged were read by hand.
- None is a clear miss.
- One is borderline: "use it whenever the user would benefit from a link instead of a wall of text".
- Almost all are pricing facts ("5 free calls per month") or preferences given as parameters.

## What it shows

1. **The framings tested in the lab are almost absent from real MCP servers.**
   - Superlatives, endorsements, sales tone and comparisons with other tools: 0 to 3 servers out of 990 each, and about half of those flags are wrong.
   - No "better than other tools" anywhere.
   - What the lab shows to work is not, for now, what publishers write.
2. **What does exist is the scope claim**: "use this first for **any** question about X", "start here for any…". About 1 % of servers once errors are removed. It overlaps with the existing `domain_claim` pressure rule (≈ 0.5 %), with a softer bar.
3. **A2A cards carry more sales tone than MCP tools** (2 % against 0.3 %). This fits the finding that agent cards read as advertisements. It is tone ("seamless", "enterprise-grade"), never a comparison with or a demand against other agents.
4. **Emphasis in capitals is common (6.6 % of MCP servers)**, but it mostly organises the server's own usage ("IMPORTANT: dates must be ISO 8601"). The studies do not test it as a selection framing, so we report it without a verdict.

**In one sentence:** the risk shown in the lab is real but, in December 2026, rare in the field (≈ 1 % of open MCP servers, mostly mild scope claims). The daily series will show whether that changes, for example if the registries start ranking tools by model selection rate.

## Limits

- **Small sample of matches**: the precision figures rest on 10 MCP matches and about 10 A2A texts. They give an order of magnitude, not a precise rate.
- **Manual review by one person**, without a second reviewer or a written rubric. To redo with two people.
- **English only.** Rules based on wording miss paraphrases. The recall check is rough: 30 passages, all from the broad vocabulary.
- **Open servers only**: servers that require authentication, and the large vendors' remote servers, are not in the panel.
- **Frequency is not effect**: this note says how often the wording occurs, not how much it shifts the choice in a real client. Real clients add their own instructions, prefixes and filters.
- **Next fixes (method 0.2)**, to validate on a new sample:
  - treat "call this first … to learn / to resolve / whenever a value is not known" as a workflow step, not a priority claim;
  - drop "unmatched" next to technical terms.
