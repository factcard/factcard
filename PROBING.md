# About the Factcard probe

If you run an MCP server or publish an A2A Agent Card and you saw requests with the User-Agent `factcard-research/0.1`, this page explains what they are and how to stop them.

## What it is

Factcard is an independent, non-commercial observatory of how AI agents and tools describe themselves to the models that pick them. It measures the text a model reads before it chooses a tool: MCP tool descriptions, server instructions, A2A Agent Cards. Methods, scripts and aggregate results are in this repository.

## What the probe does

| | |
|---|---|
| **Who is contacted (MCP)** | Remote MCP servers listed in the official MCP registry (`registry.modelcontextprotocol.io`) with a public `streamable-http` endpoint. One endpoint per host. |
| **Requests (MCP)** | `initialize`, `notifications/initialized`, `tools/list`. Nothing else. |
| **Who is contacted (A2A)** | Domains that published a public A2A Agent Card, the 310 domains of the SECCARD research corpus (arXiv 2611.18887) and 580 hosts named in Agent Cards published on GitHub. |
| **Requests (A2A)** | One `GET` of the public card at `/.well-known/agent-card.json`, and only if that fails, `/.well-known/agent.json`. If the card is signed, one `GET` of the key document it names (`jku`, `did:web` document, or `/.well-known/jwks.json` when it names only a key id). The agent itself is never called. |
| **What is never done** | No tool or agent is called. No authentication is attempted, no credentials are sent, nothing is written to your server. |
| **How often** | Fixed panels (1,000 MCP servers, 890 A2A hosts): once a day (exceptionally twice, if a pass is re-run). Occasional one-off samples of 2,500 to 3,000 hosts for the published measurements (five in December 2026). |
| **Rate** | At most 8 MCP requests and 16 card requests in parallel across all hosts; one connection per host at a time; 15 s timeout; cards larger than 2 MB are not read. |
| **User-Agent** | `factcard-research/0.1 (read-only MCP tools/list; +https://factcard.dev/probing)` for MCP, `factcard-research/0.1 (read-only fetch of public agent cards; +https://factcard.dev/probing)` for A2A cards |
| **DNS measurements** | Read-only queries through a public DNS-over-HTTPS resolver for agent-related records (`_agents`, `_ans-badge`, `_apertoid`, …). Your servers are not contacted for these. |

## What is kept and what is published

- **Kept privately**: the tool list and instructions your server returned, or the Agent Card your domain served, once per version, to detect changes over time.
- **Published**: aggregates only (counts, medians, shares) and short verbatim quotations in reports, **without naming the publisher** when the quoted text is addressed to the model. Products may be named for neutral, verifiable facts (for example "two servers expose the same tool").
- **Never published**: raw archived content, configuration files collected for inventory studies.

## How to opt out

Any of these works (also at https://factcard.dev/probing):

1. **Open an issue** in this repository using the "Opt out of probing" template, with the host name (for example `mcp.example.com`, or `*.example.com` for all subdomains). You do not need to give a reason.
2. **Write to contact@factcard.dev** with the host name.
3. **Answer with HTTP 403** to requests carrying the `factcard-research` User-Agent. A host that answers 403 on three passes in a row is excluded automatically. We count it apart from requests: a 403 can also come from a firewall.

What happens next:

- the host is added to our exclusion list within 7 days and is never contacted again, by the daily panel or by future samples;
- on request, content already archived for that host is deleted from the private archive;
- the list of names is private; only totals are published ([`observatory/optout.txt`](observatory/optout.txt)), requests and automatic exclusions apart;
- the host is counted only as "opted out" or "excluded after repeated 403", never as "down", and leaves the denominator of availability figures (until 29 December 2026 the home page wrongly kept it there).

## Contact

Questions about the method: open an issue in this repository, or write to contact@factcard.dev.
