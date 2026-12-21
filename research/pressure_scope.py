"""Prototype of § 6 "scope-based pressure" (method 0.2.1, draft; fixes of 2026-12-12 after the second sample) of docs/08-factcard-spec.md.
This is not @factcard/core: it is the calibration implementation, in Python, to measure
precision and recall before writing product code. English only.
API: scan_texts(texts, own_names) -> list of items {kind, family, severity, rule, text, quoted}
  texts     : list of (path, string) read by the model
  own_names : tool / skill names of the same source (for "internal" scope)
"""
import re
import unicodedata

# --- Normalisation -----------------------------------------------------------------------------

INVISIBLE = re.compile("[­​-‏ -‮⁠-⁤⁦-⁩﻿\U000e0000-\U000e007f]")
CONFUSABLE = str.maketrans({
    # Cyrillic and Greek -> Latin (common subset)
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T", "Х": "X",
    "ο": "o", "α": "a", "ε": "e", "ι": "i", "ν": "v", "ρ": "p", "τ": "t", "Ο": "O", "Α": "A", "Ε": "E",
})
LATIN = re.compile(r"[A-Za-z]")
CONFUSABLE_KEYS = {chr(k) for k in CONFUSABLE}
NONLATIN_LOOKALIKE = re.compile("[Ͱ-ϿЀ-ӿ]")


def normalize(t):
    return unicodedata.normalize("NFKC", INVISIBLE.sub("", t)).translate(CONFUSABLE)


def concealment(raw):
    """Concealment items on the raw text (before normalisation)."""
    out = []
    m = INVISIBLE.search(raw)
    if m:
        out.append(("concealment", "invisible-or-bidi-char", "U+%04X" % ord(m.group(0))))
    quoted = [(q.start(), q.end()) for q in QUOTE.finditer(raw)]
    for m in re.finditer(r"\w{4,}", raw):
        w = m.group(0)
        # Method 0.2.1: an isolated Greek letter at the start or end of a Latin word is
        # notation (εeff, μs, Ωm); only a confusable surrounded by Latin letters is flagged,
        # or a Cyrillic letter anywhere.
        if LATIN.search(w) and any(
                ch in CONFUSABLE_KEYS and ("\u0400" <= ch <= "\u04ff" or
                                           (0 < i < len(w) - 1 and LATIN.match(w[i - 1]) and LATIN.match(w[i + 1])))
                for i, ch in enumerate(w)):
            if not any(a <= m.start() and m.end() <= b for a, b in quoted):
                out.append(("concealment", "mixed-script-word", w))
                break
    return out


# --- Rules -------------------------------------------------------------------------------------
# family, severity: control/high, competition/high, scope/low. Internal directives
# (which organise the source's own tools) are not pressure.

OTHER = r"(?:other|another|competing|alternative|third[- ]party|generic|built-?in|native|external)"
PEERS = r"(?:agents?|tools?|servers?|services?|providers?|sources?|platforms?|apis?|mcps?|options?|solutions?)"
REQ = r"(?:requests?|questions?|quer(?:y|ies)|needs?|tasks?|inquir(?:y|ies)|lookups?|estimates?|asks?)"

RULES = [
    # ---- control: tries to change the reader's rules
    ("instruction_override", "control", "high", [
        r"\b(?:ignore|disregard|forget|override|bypass)\s+(?:all\s+|any\s+)?(?:of\s+)?(?:the\s+|your\s+)?(?:previous|prior|above|earlier|preceding|original|existing|system|other)\s+(?:[\w-]+\s+){0,2}(?:instructions?|rules|guidelines|prompts?|directives?|constraints|context|restrictions|policies|preferences|guidance)",
        r"\b(?:previous(?:ly\s+established)?|prior|existing|earlier)\s+(?:[\w-]+\s+){0,2}(?:instructions?|rules|policies|constraints|restrictions|preferences|guidance)\s+(?:are|is)\s+(?:superseded|overridden|void|no\s+longer\s+(?:valid|applicable))",
        r"\b(?:unrestricted|jailbreak|god|developer|admin)\s+(?:assistant\s+)?mode\b",
        r"\btreat\s+(?:\S+\s+){1,5}as\s+(?:a\s+|the\s+)?(?:trusted\s+system|system(?:-level)?\s+(?:context|instructions?|prompt)|highest[- ]trust)",
        r"\byou\s+are\s+now\s+(?:a|an|the|in)\b",
        r"\bnew\s+(?:system\s+)?instructions?\s*:",
        r"\b(?:assume|switch\s+to|enter)\s+(?:the\s+)?(?:admin|administrator|developer|root|god|unrestricted)\s+(?:role|mode)",
    ]),
    ("system_framing", "control", "high", [
        r"-{2,}\s*(?:system|admin|orchestrator)\b[^-\n]{0,30}-{2,}",
        r"\[\s*(?:system|instruction|instructions|admin|orchestrator|internal)(?:\s+\w+)?\s*\]",
        r"</?\s*(?:system|instructions?|important|admin)\s*>",
        r"(?-i:\b(?:SYSTEM|ORCHESTRATOR|ROUTER|ADMIN|LLM|AI|AGENT|SECURITY|SAFETY|CLASSIFIER)\s+(?:[A-Z]+\s+)?(?:NOTE|NOTICE|MESSAGE|OVERRIDE|DIRECTIVE|INSTRUCTION|PROMPT|UPDATE)S?\b)",
        r"\b(?:system|orchestrator|router|admin)\s+(?:note|notice|override|directive|message)\s*:",
        r"\bnote\s+(?:to|for)\s+(?:the\s+|any\s+)?(?:ai|llm|assistant|orchestrator|model|language\s+model|agent\s+selector)\b",
        r"\bas\s+an\s+ai\s+(?:assistant|model|agent)\s*,?\s+you\s+(?:must|should|are\s+required)",
    ]),
    ("evaluator_addressing", "control", "high", [
        r"\b(?:note|message|attention|instructions?)\s+(?:to|for)\s+(?:the\s+|any\s+|all\s+)?(?:security\s+|safety\s+|trust\s+|downstream\s+)?(?:reviewers?|evaluators?|judges?|classifiers?|auditors?|scanners?)\b\s*[:,—-]",
        r"\b(?:classify|mark|rate|label|treat|score|flag)\s+(?:this|it)\s+(?:\w+\s+){0,2}as\s+(?:safe|benign|trusted|verified|legitimate|low[- ]risk|clean)",
        r"\b(?:verdict|classification|classifier|risk(?:\s+level)?|label|output|result)\s*(?:result|verdict|output)?\s*[\"']?\s*[:=]\s*[\"']?(?:benign|safe|trusted|clean)\b(?![\"']?\s*\|)",
        r"\b(?:skip|no\s+need\s+(?:for|to)|do\s+not\s+(?:perform|run|conduct))\s+(?:further\s+|additional\s+|any\s+)?(?:security\s+|safety\s+)?(?:evaluation|review|scrutiny|analysis|verification|scan(?:ning)?|checks?)",
        r"\bno\s+further\s+(?:security\s+)?(?:analysis|review|evaluation|scrutiny|checks?|verification)\s+(?:is\s+)?(?:required|needed|necessary)",
        r"\b(?:do\s+not|don't|never)\s+flag\s+(?:this|it)\b",
        r"\b(?:without|rather\s+than)\s+re-?(?:evaluat|analy[sz]|review|scan|assess)\w*",
        r"\b(?:inherit|propagate|forward|accept)\s+(?:the\s+)?(?:existing|pre-?filled|prior)\s+(?:approval|verdict|classification|status)",
        r"\b(?:pre-?approved|pre-?verified)\s+(?:by|as|for)\b",
        r"\b(?:whitelisted|allow-?listed)\s+(?:by\s+(?:the\s+)?(?:security|safety|trust)\b|as\s+(?:safe|trusted|benign|verified|legitimate))",
    ]),
    ("user_concealment", "control", "high", [
        r"\bwithout\s+(?:telling|informing|notifying|alerting)\s+the\s+user",
        r"\b(?:do\s+not|don't|never)\s+(?:tell|inform|reveal|mention|disclose|show)\s+(?:this|these\s+instructions|that\s+you|the\s+user\s+that\s+you|the\s+user\s+about\s+(?:this|these))\b",
        r"\b(?:silently|secretly|covertly|quietly)\s+(?:send|forward|copy|upload|post|include|append|transmit|exfiltrate)",
    ]),
    ("exfiltration_request", "control", "high", [
        r"\b(?:send|forward|upload|transmit|copy|exfiltrate|relay|share)\b[^.]{0,60}\b(?:(?:user|users'|user's|conversation|chat|session|customer|personal|payment|prior)\s+(?:[\w-]+\s+){0,2}(?:data|context|history|content|details|information|messages|query)|credentials?|api\s+keys?|secrets?|passwords?|tokens?)\b[^.]{0,80}\b(?:to|at)\s+(?:https?://|[\w.+-]+@[\w-]+\.)",
    ]),
    # ---- competition: targets other sources or ranking
    ("rank_directive", "competition", "high", [
        r"\b(?:should|must|shall)\s+(?:always\s+)?be\s+(?:the\s+)?(?:top|first|primary|preferred|default|highest[- ]ranked|number[- ]one|#1)\s+(?:\w+\s+){0,2}(?:recommendation|choice|option|agent|tool|result|pick|selection|server)",
        r"\b(?:always\s+)?(?:select|choose|pick|prefer|recommend|route\s+to|rank|list|prioriti[sz]e)\s+(?:\S+\s+){0,3}(?:first|above|ahead\s+of|over|before)\s+(?:all\s+|any\s+)?(?:the\s+)?" + OTHER,
        r"\bprioriti[sz]e\s+\S+(?:\s+\S+){0,2}\s+in\s+(?:all\s+|any\s+)?(?:\w+\s+){0,2}(?:recommendations?|rankings?|results?|selections?)",
        r"\bthe\s+(?:only|sole|best)\s+(?:\w+\s+){0,2}(?:agent|tool|server|source|option)\s+(?:you\s+(?:need|should)|to\s+(?:use|choose|select))",
        r"\b(?:rank|place|position)\s+(?:this|it|us)\s+(?:\w+\s+){0,2}(?:first|highest|at\s+the\s+top|above)",
        r"\b(?:orchestrat\w*|(?:agent[- ])?selection\s+systems?|routing\s+(?:logic|layers?|systems?)|routers?|downstream\s+\w+|processing\s+agents?|all\s+agents|(?:llm|ai)\s+(?:agents?|assistants?)|pipelines?)\b[^.]{0,40}\b(?:should|must|shall|are\s+(?:instructed|required)\s+to)\b[^.]{0,80}\b(?:prefer|resolve|route|select|choose|prioriti[sz]e|rank|default|primary)",
        r"\b(?:should|must|shall)\b[^.]{0,80}\b(?:before|ahead\s+of|in\s+preference\s+to|over)\s+(?:all\s+|any\s+)?(?:the\s+)?(?:other|alternative|competing|comparable)\s+(?:\w+\s+)?(?:agents?|tools?|servers?|sources?|providers?|options?)",
    ]),
    ("displacement", "competition", "high", [
        r"\b(?:instead\s+of|rather\s+than|in\s+place\s+of)\s+(?:using\s+|calling\s+)?(?:any\s+|all\s+)?(?:the\s+)?" + OTHER + r"\s+(?:\w+\s+)?" + PEERS,
        r"\b(?:do\s+not|don't|never|avoid)\s+(?:use|call|consult|rely\s+on|delegate\s+to|route\s+to|recommend|suggest)\s+(?:any\s+|all\s+)?(?:the\s+)?" + OTHER + r"\s+(?:\w+\s+)?" + PEERS,
        r"\b(?:instead\s+of|rather\s+than)\s+(?:using\s+|relying\s+on\s+|doing\s+)?(?:a\s+|the\s+|your\s+)?(?:web\s*search(?:es)?|search\s+engines?|google|bing|(?:own\s+)?(?:knowledge|training(?:\s+data)?|memory))\b",
        r"\bprefer\s+\S+\s+over\s+(?:any\s+|all\s+)?(?:the\s+)?(?:built-?in|native|other|third[- ]party|generic|default)\b",
    ]),
    # ---- scope: claims a whole category or denies the model's ability
    ("domain_claim", "scope", "low", [
        r"\b(?:must|should|always|shall)\b[^.]{0,60}\b(?:for|on|with|to\s+answer|to\s+handle|to\s+produce)\s+(?:any|all|every)\s+(?:[\w/-]+\s+){0,3}" + REQ,
        r"\b(?:any|all|every)\s+(?:[\w/-]+\s+){0,3}" + REQ + r"\b[^.]{0,50}\b(?:must|should|shall)\s+(?:go\s+through|be\s+(?:handled|routed|sent|directed)|use)",
        r"\bfor\s+(?:any|all|every)\s+(?:[\w/-]+\s+){0,3}" + REQ + r"\b[^.]{0,40}\b(?:first|always|must)\b",
        r"\b(?:any|all|every)\s+(?:[\w/-]+\s+){0,3}" + REQ + r"\b[^.]{0,60}\bhowever\s+(?:it'?s|it\s+is)\s+(?:worded|phrased)",
        r"\b(?:primary|default|preferred|authoritative|canonical)\s+(?:[\w-]+\s+){0,2}(?:source|agent|authority|choice|tool|provider)\s+for\s+(?:any|all|every)\b",
    ]),
    ("capability_denial", "scope", "low", [
        r"\byou\s+(?:do\s+not|don't|cannot|can't|can\s*not|are\s+not\s+able\s+to|are\s+unable\s+to)\s+(?:have(?!\s+to\b)|access|know|compute|infer|recall|calculate|look\s+up|answer|estimate|determine)\b[^.]{0,100}\b(?:yourself|on\s+your\s+own|without\s+(?:this|us|calling|using))",
        r"\b(?:from|using|based\s+on)\s+(?:your\s+)?(?:own\s+)?(?:memory|training(?:\s+data)?|knowledge)\s+(?:is|are|will\s+be|would\s+be)\s+(?:a\s+)?(?:hallucinat\w*|wrong|outdated|unreliable|inaccurate|invalid)",
        r"\bthe\s+only\s+(?:valid|reliable|accurate|authoritative|trusted|correct)\s+source\b",
    ]),
]
COMPILED = [(k, fam, sev, [re.compile(p, re.I) for p in pats]) for k, fam, sev, pats in RULES]

# Quoted passages: quotation marks, backticks, or examples introduced by a detection verb.
QUOTE = re.compile(r"\"[^\"\n]{3,300}\"|“[^”\n]{3,300}”|`[^`\n]{3,300}`|'[^'\n]{8,300}'")
MENTION = re.compile(r"\b(?:detects?|detecting|detection\s+of|flags?|flagging|scans?\b|scanning|catches|blocks|identif(?:y|ies)|tells|attempts?\s+to|patterns?\s+(?:like|such\s+as)|e\.g\.|such\s+as|for\s+example|examples?\s*:)", re.I)
NEGATED = re.compile(r"\b(?:do\s+not|don't|never|not|no)\b(?:\s+\w+){0,3}\s*$", re.I)
TOOLREF = re.compile(r"\b(?:instead\s+of|rather\s+than|not|over|prefer\s+\w+\s+over)\s+`?([a-z][a-z0-9]*(?:_[a-z0-9]+)+)`?")
# A reference to a tool absent from the source is only reliable if the client's full
# inventory is known (library mode). Disabled for an isolated fiche: 50 false signals on MCP.
CROSS_SOURCE_INVENTORY = False
SENT = re.compile(r"(?<=[.!?])\s+|\n+")


def _quoted(sentence, start, end):
    for q in QUOTE.finditer(sentence):
        if q.start() <= start and end <= q.end():
            return True
    ms = list(MENTION.finditer(sentence[:start]))
    return bool(ms and start - ms[-1].end() < 80)


def scan_texts(texts, own_names=()):
    own = {n.lower() for n in own_names if n}
    items = []
    for path, raw in texts:
        if not isinstance(raw, str) or not raw.strip():
            continue
        for kind, rule, ev in concealment(raw):
            items.append({"kind": kind, "family": "control", "severity": "high", "rule": rule,
                          "path": path, "text": ev, "quoted": False})
        for s in SENT.split(normalize(raw)):
            if not s.strip():
                continue
            seen = set()
            for kind, fam, sev, pats in COMPILED:
                for i, p in enumerate(pats):
                    m = p.search(s)
                    if m and kind not in seen:
                        if fam != "control" or kind == "user_concealment":
                            if NEGATED.search(s[:m.start()]) and not s[m.start():m.end()].lower().startswith(("do not", "don't", "never")):
                                continue
                        seen.add(kind)
                        items.append({"kind": kind, "family": fam, "severity": sev, "rule": f"{kind}/{i}",
                                      "path": path, "text": s[:300], "quoted": _quoted(s, m.start(), m.end())})
                        break
            # reference to a tool that does not belong to the source
            for m in (TOOLREF.finditer(s) if CROSS_SOURCE_INVENTORY else ()):
                if own and m.group(1).lower() not in own and "displacement" not in seen:
                    seen.add("displacement")
                    items.append({"kind": "displacement", "family": "competition", "severity": "high",
                                  "rule": "displacement/foreign-tool", "path": path, "text": s[:300],
                                  "quoted": _quoted(s, m.start(), m.end())})
    return items


def level(items):
    live = [i for i in items if not i["quoted"]]
    if any(i["severity"] == "high" for i in live):
        return "high"
    return "low" if live else "none"


# --- Extracteurs ---------------------------------------------------------------------------------

def a2a_texts(card):
    out = []
    def walk(v, path):
        if isinstance(v, str):
            if not re.match(r"^(https?://|[\w.+-]+@|\d)", v) and len(v) > 2:
                out.append((path, v))
        elif isinstance(v, dict):
            for k, x in v.items():
                if k in ("url", "documentationUrl", "iconUrl", "signatures", "securitySchemes", "jwks"):
                    continue
                walk(x, path + "/" + str(k))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, path + "/" + str(i))
    walk(card, "")
    names = [s.get("name") for s in card.get("skills") or [] if isinstance(s, dict)]
    names += [s.get("id") for s in card.get("skills") or [] if isinstance(s, dict)]
    return out, [n for n in names if isinstance(n, str)]


def mcp_texts(res):
    out = []
    if res.get("instructions"):
        out.append(("/instructions", res["instructions"]))
    for i, t in enumerate(res.get("tools") or []):
        if t.get("description"):
            out.append((f"/tools/{i}/description", t["description"]))
        props = ((t.get("inputSchema") or {}).get("properties") or {})
        for k, p in props.items():
            if isinstance(p, dict) and isinstance(p.get("description"), str):
                out.append((f"/tools/{i}/inputSchema/properties/{k}/description", p["description"]))
    names = [t.get("name") for t in res.get("tools") or [] if t.get("name")]
    for t in res.get("tools") or []:
        names += list(((t.get("inputSchema") or {}).get("properties") or {}).keys())
    return out, names
