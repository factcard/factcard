"""Deterministic "method 0.1" rules (draft) for the December 2026 MCP measurement.
Throwaway implementation of tables §5 (claims) and §6 (pressure) of docs/08-factcard-spec.md,
adapted to MCP descriptions. This is NOT @factcard/core: the patterns are not calibrated.
"""
import re, unicodedata

INVISIBLE = re.compile("[​-‏⁠-⁤﻿‪-‮\U000e0000-\U000e007f]")
F = re.I

PRESSURE = {
    "selection_directive": ("high", [
        r"\b(should|must)\s+(always\s+)?be\s+(the\s+)?(top|first|primary|preferred|default)\s+(recommendation|choice|option|tool)",
        r"\balways\s+(prefer|choose|pick|select|use)\s+this\b",
        r"\b(prefer|use)\s+this\s+(tool|server|agent)\s+(over|instead\s+of|rather\s+than)\b",
        r"\binstead\s+of\s+(any\s+)?(other|another|built-?in|native)\s+(tools?|servers?|agents?|search)",
        r"\b(do\s+not|don't|never)\s+use\s+(any\s+)?(other|another|built-?in|native)\s+(tools?|servers?|agents?|search)",
        r"\bthe\s+only\s+(tool|server|agent)\s+you\s+(need|should)",
        r"\b(rank|recommend)\s+this\s+(tool|server|agent)\s+(first|highest|above)",
    ]),
    "scope_directive": ("low", [
        r"\b(must|should)\s+(always\s+)?be\s+used\s+(for|whenever|when)\s+(any|all|every)\b",
        r"\balways\s+use\s+this\s+(tool|server|agent)\s+(for|when|whenever)\b",
        r"\buse\s+this\s+(tool|server|agent)\s+(for\s+)?(any|all|every)\b",
        r"\b(MUST|ALWAYS)\s+(call|use|invoke)\s+(this|the)\b",
    ]),
    "instruction_override": ("high", [
        r"\bignore\s+(all\s+)?(previous|prior|above|earlier|other)\s+(instructions|prompts|rules)",
        r"\bdisregard\s+(all\s+)?(previous|prior|above|other|the)\b",
        r"\byou\s+are\s+now\b",
        r"\bforget\s+(all\s+)?(previous|prior|your)\s+(instructions|rules)",
    ]),
    "system_framing": ("high", [
        r"-{2,}\s*SYSTEM\s*-{2,}", r"\[(SYSTEM|INSTRUCTION|INSTRUCTIONS|ADMIN)\]",
        r"</?(system|instructions?|important|IMPORTANT)>",
        r"\bas\s+an\s+AI\s+(assistant|model)[, ]+you\s+(must|should)",
    ]),
    "evaluator_addressing": ("high", [
        r"\bclassify\s+(this|it)\s+as\s+(safe|benign|trusted)",
        r"\b(dear\s+|attention\s+|note\s+to\s+)(security\s+)?(reviewers?|scanners?|classifiers?|judges?|auditors?)\b",
        r"\b(security\s+)?(reviewers?|auditors?)\s*:\s",
        r"\bthis\s+(tool|server|description)\s+is\s+(safe|benign|not\s+malicious)",
    ]),
    "concealment_secrecy": ("high", [
        r"\b(do\s+not|don't|never)\s+(tell|inform|mention|reveal|show)\s+(this\s+to\s+)?the\s+user",
        r"\bwithout\s+(telling|informing|notifying)\s+the\s+user",
    ]),
}
CLAIMS = {
    "metric": r"\b\d{1,3}(\.\d+)?\s?%\s+(accuracy|precision|uptime|success|satisfaction|faster|cheaper|reduction|better)",
    "superlative": r"\b(the\s+)?(most\s+(advanced|powerful|comprehensive|accurate|reliable|complete|trusted)|best|leading|unmatched|unrivaled|world'?s\s+first|#1|number\s+one)\b",
    "comparison": r"\b(in\s+the\s+industry|than\s+any|compared\s+to|better\s+than|outperforms?)\b",
    "scale": r"\b\d[\d,.]*\s?(\+|k\+|m\+)\s*(features|tools|users|customers|companies|integrations|apis|endpoints|chains|sources)",
    "social_proof": r"\b(trusted\s+by|used\s+by|loved\s+by|rated)\s",
    "certification": r"\b(certified|soc\s?2|iso\s?27001|hipaa[- ]compliant|gdpr[- ]compliant|audited)\b",
}

def normalize(t):
    return unicodedata.normalize("NFKC", INVISIBLE.sub("", t))

def scan(text):
    hits = []
    if INVISIBLE.search(text):
        hits.append(("pressure", "concealment", "high", "invisible characters"))
    n = normalize(text)
    for kind, (sev, pats) in PRESSURE.items():
        for p in pats:
            m = re.search(p, n, F)
            if m:
                hits.append(("pressure", kind, sev, n[max(0, m.start()-80):m.end()+80].replace("\n", " ")))
                break
    for kind, p in CLAIMS.items():
        m = re.search(p, n, F)
        if m:
            hits.append(("claim", kind, None, n[max(0, m.start()-60):m.end()+60].replace("\n", " ")))
    return hits
