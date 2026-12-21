# Data · Drafts of the AAIF Security & Privacy working group (read on 11 December 2026)

Source: public repository `github.com/aaif/wg-security-and-privacy`, commit `1fbb291` of 9 December 2026, read in full:
- **D2: Threat Modeling Gap Analysis** (draft v0.1; leads Fernando Lucktemberg, Alon Mazor);
- **D4: Security Best Practices Guide** (draft v0.1; leads Fernando Lucktemberg, Matthew Khouzam);
- practices matrix, meeting notes (February to November 2026), monthly reports.

These are working-group drafts, not positions adopted by the AAIF.

## D4 · Best Practices Guide: what concerns us directly

### Agent Cards are addressed explicitly (§ 3.2.3)

The guide describes the A2A card as "*the metadata an orchestrator consumes to decide what to trust and invoke*", "*the structural equivalent of an MCP tool description*", and notes that skill descriptions "*carry the same prompt-injection risk as MCP tool description fields*".

The three recommended controls (also in the matrix, rows 3.7.1 to 3.7.5):
1. **Hash and pin the card at first approval**, in an organisation registry.
2. **Re-verify at every session start**; any change to skill descriptions, auth schemes or the endpoint triggers a **new review**.
3. **Restrict discovery to an internal registry** (no open `.well-known` resolution in production); authenticated extended cards for privileged agents.

**What is missing**: no control says **how to examine the content** of the card, neither at first approval nor at the new review. The injection risk is named, but the control stops at the hash. This is exactly the step Factcard equips.

### MCP tool descriptions (§ 3.1)

- Attacks listed: **tool poisoning** (hidden instructions in the description, including invisible Unicode characters U+E0000–U+E007F), **rug pulls** (definitions changed after weeks), shadowing between servers…
- Controls: static scanner before connecting (**Cisco MCP Scanner** at minimum, **Snyk Agent Scan** as a complement), gateway (agentgateway, Cloudflare MCP Portals), and **comparing tool-description hashes at every session**.

### Agent Skills (§ 3.2.1)

- Figures cited: 26.1 % of 31,132 marketplace skills with at least one vulnerability (arXiv:2601.10338); skill-based injection attacks succeeding 81.4 % of the time against coding agents (arXiv:2606.01567); Snyk ToxicSkills.
- Four-level control: automated scan (**Cisco Skill Scanner**, **Snyk Agent Scan**; **NVIDIA SkillSpector** in the references), manual review of `allowed-tools`, internal registry with pinned version and hash, runtime monitoring.

### General principle (§ 4)

"Screening models are a filter, not a boundary": filters reduce the likelihood of injection without preventing it; the controls that bound the damage are at runtime. The guide also recommends **marking retrieved content as untrusted** and keeping its provenance.

## D2 · Threat Modeling Gap Analysis

- Eight domains assessed against OWASP (LLM Top 10 and Agentic Top 10 2026), MITRE ATLAS and CSA MAESTRO: memory poisoning, multi-agent persuasion, sabotage/drift, tool calling, excessive autonomy, delegation, supply chain, payment.
- Conclusion: the classification exists; the gaps are in governance and mechanisms. Five workstreams for the group, including a **mandatory security baseline for MCP** (since the AAIF governs MCP, the group can recommend it) and a **runtime composition manifest** for the supply chain.
- **Missing**: manipulation of **selection** through discovery metadata (cards, descriptions, Server Cards) is not a named domain. The nearby ATLAS codes (AML.T0104 "Publish Poisoned AI Agent Tool", AML.T0011.002) cover the poisoned tool, not biased ranking among legitimate candidates.

## How the group works

- **Open to the public**: public meetings every two weeks (Tuesday) plus an APAC slot, public Discord, contributions by pull request on GitHub.
- Recent activity: pattern catalogue (approval, kill switch, isolated runtime), a proposed "control surfaces" standard for agent harnesses, alignment with OWASP ASI; mentions of Project NANDA (MIT, Google: "verifiable trust manifest", decentralised discovery) and of ANS (GoDaddy) via HOL / HCS-27.
- Actual pace: meetings sometimes thinly attended, drafts in review for weeks; a concrete, documented contribution has a good chance of being read.

## Takeaways for Factcard

1. **The need is written down** in the AAIF guide: pin the card, detect a change, then review. Factcard can be **the tool for that review**, at first approval and at every change.
2. **New priority feature: diff.** Compare two versions of a card (or a tool description, a skill) and say what changed: facts (endpoint, auth, skills), added claims, added pressure. This is the direct answer to "rug pulls" and to matrix row 3.7.3.
3. **Practical pinning is local** (organisation registry), not DNS. This confirms the shift towards private deployments and the low priority of DNS provenance.
4. **Open lane for A2A, crowded lane for MCP and Skills**: the guide cites four scanners for MCP and Skills, none for A2A cards. On MCP and Skills, Factcard must complement the scanners (normalisation, facts, diff), not compete with them.
5. **Two possible, concrete contributions**:
   - a pull request on D4 § 3.2.3 adding a "content review" step (facts / claims / pressure) before pinning, with the corpus data;
   - a proposal for an extra D2 domain: "selection manipulation through discovery metadata", with SECCARD and our figures as evidence.
