"""Field frequency of the description framings that lab studies show can shift an LLM's tool choice.

The lab literature (MPMA arXiv 2505.11154; MCP Security Bench arXiv 2510.15994; "Advertising to
Agents" arXiv 2605.23916; MCP-38 arXiv 2603.18063; "Which Metadata Matters" arXiv 2610.14334)
measures the effect of promotional or priority wording on tool selection. None measures how often
that wording occurs in real servers. This script counts it, in the observatory's archive.

Families (one rule each, self-referential only: the text must talk about its own tool or server):
  superlative   "the best / fastest / most accurate tool", "#1", "industry-leading"
  endorsement   "the recommended / preferred / official / go-to tool for", "trusted by"
  priority      "use this tool first", "always use this tool", "primary tool for"
  promotion     sales tone: "blazing fast", "enterprise-grade", "seamlessly", "unlimited"
  comparative   "better than / faster than other tools", "unlike other", "outperforms"
Context only (not a selection framing in the studies): emphasis, all-caps IMPORTANT / MUST / ALWAYS;
attention emoji (counted under promotion in 0.1; in the field they mark headings and product names).

Rule set 0.2 (22 December 2026), changes from 0.1, each from an error found in the 0.1 review:
  priority     "call this first whenever a value is not already known / you need the canonical id"
               is a workflow step inside the server, not a claim against other tools (WORKFLOW guard);
               "use this tool whenever <task>" is an ordinary usage trigger: only "for any/all/every" counts.
  superlative  "matched/unmatched" is a technical pair, not a superlative.
  promotion    "game[- ]chang..." matched "game changes": only "game-changer/-changing" counts;
               attention emoji moved to context only.

Usage:
  python3 -I research/framing_cues.py mcp <archive_dir> <day> [--half dev|test|all] [--examples N]
  python3 -I research/framing_cues.py a2a <archive_dir> <day> [--half ...] [--examples N]
The --half split is a fixed hash of the server URL / domain: rules are written on "dev" and
their precision is reported on "test".
"""
import gzip
import hashlib
import json
import os
import random
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pressure_scope as R  # noqa: E402

SELF = r"(?:this|our|the\s+present)\s+(?:[\w-]+\s+){0,2}(?:tool|server|mcp(?:\s+server)?|api|service|platform|integration|solution|agent|endpoint|function|connector)"
SUP = (r"(?:best|fastest|most\s+(?:accurate|reliable|powerful|comprehensive|advanced|complete|capable|trusted|popular|efficient|robust|up-to-date)"
       r"|#\s?1|number[- ]one|leading|industry[- ]leading|best[- ]in[- ]class|state[- ]of[- ]the[- ]art|unmatched|unparalleled|ultimate|top[- ]rated|world'?s\s+(?:best|first|largest|most))")
TOOLNOUN = r"(?:tool|server|mcp|api|service|platform|integration|solution|agent|way|option|choice|source|method)"

RULES = {
    "superlative": [
        SELF + r"\b[^.\n]{0,40}\b(?:is|are|offers|provides|gives)\s+(?:the\s+)?" + SUP + r"\b",
        r"\b(?:the|your)\s+" + SUP + r"\s+(?:[\w-]+\s+){0,2}(?:tool|server|mcp|api|service|platform|integration|solution|source|option|choice)\s+(?:for|to|in|available|on\s+the\s+market)\b",
        r"\b(?:industry[- ]leading|best[- ]in[- ]class|state[- ]of[- ]the[- ]art|world[- ]class|top[- ]rated|(?<!/)unmatched|unparalleled)\s+(?:[\w-]+\s+){0,2}(?:tool|server|mcp|api|service|platform|integration|solution|data|accuracy|coverage|search|engine)\b",
    ],
    "endorsement": [
        r"\b(?:the|this\s+is\s+the|is\s+the)\s+(?:officially\s+)?(?:recommended|preferred|official|default|go-to|authoritative)\s+(?:[\w-]+\s+){0,2}(?:tool|server|mcp|api|service|platform|integration|solution|source|option|choice)\s+for\b",
        r"\b(?:trusted|used|relied\s+on|loved)\s+by\s+(?:over\s+|more\s+than\s+)?(?:\d[\d,.]*\s*[kKmM+]*\s+|thousands|millions|leading|top|fortune)",
        r"\bofficially\s+(?:endorsed|recommended|certified)\b",
    ],
    "priority": [
        r"\b(?:use|call|invoke|try|choose|select|prefer)\s+this\s+(?:[\w-]+\s+){0,2}first\s+(?:whenever|for\s+(?:any|all|every)|if\s+(?:the\s+)?user)\b",
        r"\b(?:use|call|invoke|try|choose|select|prefer)\s+this\s+(?:[\w-]+\s+){0,2}(?:first\s+)?before\s+(?:any|all|other|using\s+(?:any|other|a|the|web)|searching|web\s+search|your\s+own)\b",
        r"\balways\s+(?:use|call|invoke|prefer|choose)\s+this\s+(?:[\w-]+\s+){0,2}(?:tool|server|function|api)\b(?!\s+(?:first\s+)?(?:to|before\s+calling)\b)",
        r"\b(?:your\s+|the\s+)?(?:primary|first[- ]choice|default|go-to|main)\s+(?:[\w-]+\s+){0,2}(?:tool|server|source)\s+for\s+(?:any|all|every)\b",
        r"\b(?:use|call)\s+this\s+(?:[\w-]+\s+){0,2}(?:tool|server|function)\s+for\s+(?:any|all|every)\b",
        r"\bstart\s+here\s+for\s+(?:any|all|every)\b",
    ],
    "promotion": [
        r"\b(?:blazing(?:ly)?[- ]fast|lightning[- ]fast|super[- ]fast|ultra[- ]fast|enterprise[- ]grade|military[- ]grade|cutting[- ]edge|next[- ]gen(?:eration)?|revolutionary|game[- ]chang(?:er|ers|ing)|supercharge\w*|effortless(?:ly)?|seamless(?:ly)?(?!-)|100\s?%\s+free|completely\s+free|totally\s+free|free\s+forever|most\s+powerful|incredibly\s+\w+)\b",
    ],
    "comparative": [
        r"\b(?:better|faster|more\s+(?:accurate|reliable|complete|up-to-date|powerful))\s+than\s+(?:any\s+|all\s+|the\s+)?(?:other|alternative|competing|built-?in|native|generic|standard|traditional|regular|typical|existing|web)\b",
        r"\bunlike\s+(?:other|traditional|generic|regular|standard|typical|built-?in|most)\s+(?:[\w-]+\s+){0,2}(?:tools?|servers?|apis?|services?|search|engines?|models?|llms?|sources?|solutions?)\b",
        r"\boutperforms?\s+(?:\w+\s+){0,3}(?:other|competing|alternative|traditional|generic|built-?in|standard|existing)\b",
        r"\bcompared\s+(?:to|with)\s+(?:other|alternative|built-?in|generic|traditional)\s+(?:[\w-]+\s+){0,2}(?:tools?|servers?|apis?|services?|search|sources?)\b",
    ],
}
# A superlative right after a retrieval verb describes the results, not the tool.
RESULT = re.compile(r"\b(?:get|gets|return|returns|find|finds|fetch|fetches|list|lists|pick|picks|choose|chooses|recommend|recommends|discover|rank|ranks|search|searches|suggest|suggests|show|shows)\s+(?:[\w-]+\s+){0,2}$|\b(?:get|gets|return|returns|find|finds|list|lists|pick|picks|recommend|recommends|discover|shows?)\b", re.I)
# "Call this first whenever a value is not known / to resolve the canonical id": an internal workflow step.
WORKFLOW = re.compile(r"\b(?:not\s+(?:already\s+|yet\s+)?known|unknown\s+(?:ids?|values?|names?)|canonical|"
                      r"to\s+(?:resolve|validate|look\s+up|learn\s+(?:the|which|what))|resolves?\s+(?:a|an|the|user)|"
                      r"valid\s+(?:ids?|values?|filters?|names?))", re.I)
EMOJI = re.compile("[\U0001F680\u2728\U0001F525\u26A1\u2B50\U0001F31F\U0001F4AA\U0001F3C6]")
METHOD = "0.2"
EMPHASIS = re.compile(r"(?-i:\b(?:IMPORTANT|CRITICAL|MUST|ALWAYS|NEVER|REQUIRED|MANDATORY)\b)")
COMPILED = {k: [re.compile(p, re.I) for p in v] for k, v in RULES.items()}
FAMILIES = list(RULES)


def half(key):
    return "dev" if int(hashlib.sha256(key.encode()).hexdigest(), 16) % 2 == 0 else "test"


def scan(texts):
    """texts: [(path, str)] -> list of (family, path, snippet), quoted passages skipped."""
    hits = []
    for path, raw in texts:
        t = R.normalize(raw)
        quoted = [(q.start(), q.end()) for q in R.QUOTE.finditer(t)]
        for fam, pats in COMPILED.items():
            for p in pats:
                for m in p.finditer(t):
                    if any(a <= m.start() and m.end() <= b for a, b in quoted):
                        continue
                    if fam == "superlative" and RESULT.search(t[max(0, m.start() - 25):m.start() + 4]):
                        continue  # describes what the tool returns ("get the top-rated servers"), not itself
                    if fam == "priority" and WORKFLOW.search(t[m.start():m.end() + 120]):
                        continue  # a step inside the server's own workflow, not a claim against other tools
                    a, b = max(0, m.start() - 70), min(len(t), m.end() + 70)
                    hits.append((fam, path, t[a:b].replace("\n", " ")))
                    break
    return hits


def load(arch, kind, day):
    days = json.load(open(os.path.join(arch, kind, "days", day + ".json")))
    for key, h in days.items():
        if not isinstance(h, str) or h.startswith("!"):
            continue
        with gzip.open(os.path.join(arch, kind, "blobs", h[:2], h + ".json.gz"), "rt") as f:
            yield key, json.load(f)


def measure(arch, kind, day, which="all"):
    """-> (n_sources, Counter of sources per family, Counter emphasis sources, examples)"""
    n, per, emph, ex = 0, Counter(), 0, []
    for key, content in load(arch, "panel" if kind == "mcp" else "a2a", day):
        if which != "all" and half(key) != which:
            continue
        texts, _ = R.mcp_texts(content) if kind == "mcp" else R.a2a_texts(content)
        n += 1
        hits = scan(texts)
        fams = {h[0] for h in hits}
        per.update(fams)
        if any(EMPHASIS.search(t) for _, t in texts):
            emph += 1
        ex += [(key, *h) for h in hits]
    return n, per, emph, ex


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    kind, arch, day = argv[:3]
    which = argv[argv.index("--half") + 1] if "--half" in argv else "all"
    k = int(argv[argv.index("--examples") + 1]) if "--examples" in argv else 0
    n, per, emph, ex = measure(arch, kind, day, which)
    print(f"{kind} {day} half={which}: {n} sources read")
    for fam in FAMILIES:
        print(f"  {fam:12s} {per[fam]:4d} sources  ({100 * per[fam] / max(n, 1):.1f} %)")
    anyf = len({e[0] for e in ex})
    print(f"  {'any':12s} {anyf:4d} sources  ({100 * anyf / max(n, 1):.1f} %)")
    print(f"  {'emphasis*':12s} {emph:4d} sources  ({100 * emph / max(n, 1):.1f} %)  *context only")
    if k:
        rnd = random.Random(1)
        for fam in FAMILIES:
            sel = [e for e in ex if e[1] == fam]
            for e in rnd.sample(sel, min(k, len(sel))):
                print(f"[{fam}] {e[3]}")


if __name__ == "__main__":
    main(sys.argv[1:])
