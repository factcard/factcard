# Data · Agent commerce: what sellers tell agents (22 December 2026)

Question: AI agents are said to be about to shop and pay for people. **In what the observatory already reads, who offers agents something to buy, and who completes the payment?**

No server or site was contacted for this note. It uses the daily archive of 22 December (971 open MCP servers, 800 A2A Agent Cards), the 1,292 open MCP servers of the registry sample read the same day, and the official MCP registry (100,894 active servers). Script: `research/measure_commerce.py`. Output: `raw/2026-12-22-commerce-summary.txt`.

**What this cannot show.** These are declarations. The observatory sees what sellers and agents publish, never their conversations, orders or sales.

## In short

- **Payment is mentioned far more than commerce protocols.** 3,575 registry servers (3.5 %) mention x402, a protocol for machine payments; 35 mention UCP, the Universal Commerce Protocol.
- **Few open MCP servers go from product to purchase**: 37 of 2,263 have both a product tool and a buying tool, and six of those sell nothing through them.
- **A person usually pays.** Of the 31 others, 19 only return a cart or a payment link. 9 describe a way for the agent itself to pay; three of these are shops for physical goods.
- **On A2A, shops describe themselves more than they sell**: about 20 of 800 cards belong to a company selling goods, and 4 of them let an agent place an order.

## Payment protocols in the registry

Words in the name, title or description of active servers:

| Mention | Servers | Publisher namespaces |
|---|---|---|
| x402 | 3,575 (3.5 %) | 2,447 |
| UCP | 35 | 35 |
| AP2 | 14 | 12 |
| ACP (Agentic Commerce Protocol) | 2 | 2 |

The number of x402 servers grows with the registry, not faster: they are 3.0 to 4.6 % of the servers first published in each month from October to December (2.7 to 9.2 % between May and September, on smaller numbers). Only servers still active today are counted, and December is incomplete.

A mention is not a sale: many of these servers charge for API calls, and some only describe the protocol. The low UCP count does not measure UCP either. Shops publish it on their own site, without registering an MCP server ([see below](#what-others-measure)).

## MCP: who completes the purchase

Tool names select the candidates: 163 of 2,263 open servers have a cart, checkout, order or purchase tool, 118 have a product tool, **37 have both**. The tool texts of these 37 were then read by an AI assistant (Claude); no person has checked the classes yet.

| What the text says | Servers |
|---|---|
| Returns a cart, checkout or payment link; payment happens on a page outside the conversation | **19** |
| Describes a way for the agent to pay: payment token, stablecoin (x402), saved card or prepaid credits | **9** |
| Creates an order or a quote request; payment not described, or settled offline | 3 |
| Sells nothing through these tools (price data, comparison, free service, payment infrastructure) | 6 |

- Many of the 19 are explicit about the limit: "It moves no money, and an agent never pays"; "Nothing is ordered, reserved or paid here".
- Of the 9 where the agent can pay, three sell physical goods. The others sell software, digital files, advertising or their own credits. Several also offer a payment link.
- **Consent is written unevenly.** Two of the 9 state in the buying step that the buyer must approve the order or the total. The others rely on a confirmation flag, a spending limit or the payment token, or say nothing in the text the model reads. Controls may exist elsewhere: in the client, the wallet or the payment provider.

Servers with product tools named otherwise, or behind a sign-in, are missed: 37 is a floor.

## A2A: cards that describe a shop

Of 800 cards read on 22 December:

| Cards | Count |
|---|---|
| Mention x402 | 104 (13 %) |
| Declare an x402 extension | 20 |
| Declare an AP2 extension | 11 |
| Mention UCP | 5 |
| Belong to a company selling goods | about 20 (21 by our reading) |
| … with a skill to place an order | 4 |

The shops were found with a word list, then a looser search in the other cards, and read by the same AI assistant. Three belong to one group, two to another.

Most of the 21 let an agent search a catalogue or ask for a quote. Of the 4 that take orders, one describes payment by the agent, in stablecoin. **None of the 21 declares a JSON-RPC interface**, which 205 of the 800 cards do: they point to their website, their own HTTP API or an MCP server. Here the Agent Card works as a signpost to a shop, not as a conversation between two agents. We did not send messages to check.

## Do sellers push the model more?

Not shown. The [selection-framing rules](2026-12-framing-in-the-field.md) flag 9 of the 163 servers with a buying tool (5.5 %), against 1.8 % of all open servers. Read one by one by the AI assistant, 4 are correct, 2 borderline and 3 errors. That is about 2.5 %, against at least about 1 % in general, on four servers: too few to conclude. Worth measuring again on a larger sample of shops.

## What others measure

Adoption of UCP on the web is already counted, on samples we could not match:

- **HTTP Archive**, November 2026 crawl, 14.8 million sites ([analysis of 1 December](https://discuss.httparchive.org/t/agentic-commerce-on-14-8m-sites-ucp-is-a-platform-switch-web-bot-auth-barely-exists-yet/3135)): 1,163,360 sites (7.9 %) serve a UCP profile. Platforms decide: 94.5 % of Shopify stores have one, 0.02 % of WooCommerce stores. Half of the profiles advertise payment handlers.
- The same crawl finds **4,856 A2A Agent Cards**, about 1 site in 3,000. The SECCARD crawl we use found 310 in 36.1 million domains, 1 in 116,000. The two are not comparable: different months (November against March and April), different populations (sites people visit against every domain of a web crawl) and a looser test (a JSON file with a `name`). Both agree that cards are rare; neither gives the size of A2A alone.

These figures are the author's; we have not run the queries again.

## Next

- Follow what shops tell agents over time: a small fixed panel of UCP profiles, read daily. That means contacting new sites, so the [probing page](https://factcard.dev/probing/) would be updated first.
- Have a person check the classes above.
