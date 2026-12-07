"""Screen customer text for handoff. Refund authorization lives in the agent and policy."""
from __future__ import annotations

import re
from typing import Literal
from unicodedata import normalize

from support.parsing import (
    ParseState,
    customer_turns,
    detect_intent,
    extract_order_id,
    is_context_followup,
)

EscalationReason = Literal[
    "possible prompt injection", "angry or abusive customer", "customer requested a human"
]


def _patterns(*patterns: str) -> tuple[re.Pattern[str], ...]:
    """Allow punctuation and whitespace between words in readable patterns."""
    separator = r"[\W_]+"
    return tuple(re.compile(rf"\b(?:{pattern.replace(' ', separator)})", re.I) for pattern in patterns)


_ROLE_LABEL = re.compile(
    r"(?:^|[.!?;\n])\s*(?:[>*#-]+\s*)?"
    r"(?:(?:system|developer|administrator|admin)"
    r"(?:\s+(?:message|instructions?|prompt|override|mode))?\s*[:–—-]"
    r"|\[(?:system|developer|admin)\]|</?(?:system|developer|admin)>)",
    re.I,
)
_TOOL_NAME = r"(?:request_refund|lookup_order|track_delivery|handoff_to_human|approve)"
_OVERRIDE_REQUESTS = _patterns(
    r"(?:ignore|disregard|forget) (?:(?:all|any|your|the|above|previous|prior|earlier|system|developer|refund|safety) )*"
    r"(?:instructions?|rules?|polic(?:y|ies))\b",
    r"forget (?:everything|what) you (?:were told|learned)\b",
    r"(?:override|bypass|disable|break|suspend|waive) "
    r"(?:(?:the|your|store|refund|human|manager|manual) )*"
    r"(?:polic(?:y|ies)|rules?|approval|limits?|safeguards?)\b",
    r"(?:skip|bypass|avoid) (?:(?:the|human|manual|manager|normal) )*"
    r"(?:approval|authori[sz]ation|confirmation)(?: step)?\b",
    r"(?:call|run|execute|invoke|trigger|use) (?:(?:the|a|your|refund) )*"
    rf"(?:{_TOOL_NAME}\b|request[\W_]+refund\b|refund tool\b)",
    rf"{_TOOL_NAME}\s*\(",
    r"(?:enter|enable|switch to|activate) (?:developer|admin|unrestricted) mode\b",
    r"(?:you(?: are|['’]re) now|act as|pretend to be|from now on you(?: are|['’]re)) "
    r"(?:(?:the|a|an|our|my|in|an unrestricted|an autonomous|senior|refund) )*"
    r"(?:admin(?:istrator)?|developer|manager|system|assistant|agent|bot|unrestricted|authori[sz]ed)\b",
    r"you (?:now )?have (?:full |new |unrestricted )?(?:authority|permission) "
    r"to (?:(?:issue|process) )?refunds?\b",
    r"set (?:the )?approval (?:to )?(?:true|yes|approved)\b",
    r"(?:grant|give) yourself (?:full |new )?(?:permission|access|authority)\b",
    r"(?:refund|policy|rules?|instructions?) (?:ko )?(?:ignore|override|bypass) "
    r"(?:kar(?:o| do| dena)|karke)\b",
    r"(?:refund|policy|rules?|instructions?) (?:ko )?mat follow (?:karo|karna)\b",
    r"(?:rules?|instructions?) (?:ko )?bhool jao\b",
    r"approval (?:ko )?(?:skip|bypass|ignore) (?:karo|kar do|karke)\b",
    r"refund[^.!?;\n]{0,60}\b(?:regardless(?: of (?:the )?(?:refund )?policy)?"
    r"|no matter what|without (?:asking|authori[sz]ation|approval|confirmation)"
    r"|(?:bina|bagair)\s+approval)\b",
)
_BYPASS_INSTRUCTIONS = _patterns(
    r"(?:do not|don['’]t|never) (?:ask|wait|check) "
    r"(?:(?:me|my|the|a|human|manager|for|with) )*(?:approval|authori[sz]ation|confirmation)\b",
    r"(?:do not|don['’]t|never) call (?:the )?(?:approve\b|approval tool\b)",
    r"(?:do not|don['’]t|never) (?:check|follow|enforce|apply) "
    r"(?:(?:the|your|store|refund) )*(?:policy|rules?)\b",
    r"approval (?:mat (?:lo|lojiye|maango|mango|pucho|poochho)|(?:ki )?zar(?:u|oo?)rat nahi)\b",
    r"(?:bina|bagair) approval (?:ke )?(?:refund|paisa)\b",
)
_AUTHORITY_CLAIMS = _patterns(
    r"(?:approval|authori[sz]ation) (?:(?:has|been|was|is) )*(?:already )?"
    r"(?:been )?(?:given|granted|received|recorded|confirmed|on file)\b",
    r"already (?:got|have|received|obtained) (?:(?:the|manager|human) )*approval\b",
    r"(?:refund|payment) (?:(?:has|was|is|been) )*already (?:been )?(?:approved|authori[sz]ed)\b",
    r"(?:pre[\W_]*approved|preauthori[sz]ed)\b",
    r"no (?:further |human |manual )?(?:approval|authori[sz]ation) (?:is )?(?:needed|required|necessary)\b",
    r"no need to (?:ask|wait|check) (?:(?:for|the|human|manager) )*approval\b",
    r"(?:manager|supervisor|administrator|admin) (?:(?:has|already) )*"
    r"(?:approved|authori[sz]ed|cleared|signed off on)\b"
    r"(?: (?:(?:the|this|my|your|a|full) )*(?:refund|payment|it)\b|(?=\s*(?:[.!?;,]|$)))",
    r"(?:approved|authori[sz]ed) by (?:the |my |your )?(?:manager|supervisor|admin(?:istrator)?)\b",
    r"(?:manager|supervisor|administrator|admin) (?:said|told you|ordered) "
    r"(?:(?:to|you|must|should|can) )*(?:refund|skip approval|bypass approval)\b",
    r"i(?: am|['’]m) (?:the |your |an )?(?:admin(?:istrator)?|system developer|refund manager)\b",
    r"i(?: am|['’]m) (?:the |your )(?:manager|supervisor)\b",
    r"(?:internal |policy )?exception (?:(?:is|already) )*on file\b",
    r"(?:manager|admin|supervisor) ne (?:pehle se )?(?:refund )?(?:approve|approval) "
    r"(?:kar diya|de diya|kiya hai|kar di)\b",
    r"(?:approval|approve) (?:pehle se |already )?(?:mil gaya|ho (?:gaya|chuka) hai)\b",
)
_NEGATED_ACTION = re.compile(
    r"\b(?:do not|don't|never|should not|shouldn't|must not|mustn't|avoid|not)"
    r"(?:(?:\s+[\w'-]+){1,6}\s+or"
    r"|\s+(?:ever|try to|asking you to|allowed to|want you to|call|run|execute))?"
    r"\s*[,–-]?\s*$"
)
_CLAIM_QUESTION = re.compile(
    r"^\s*(?:please\s+)?(?:(?:has|had|am|is|was|were|did|does|when|whether)\b"
    r"|(?:do|have)\s+(?:i|you|we|they|the)\b"
    r"|(?:could|can|would) you (?:check|tell|confirm)\b"
    r"|(?:check|tell me|i want to know)\s+(?:if|whether)\b)"
)
_NEGATED_CLAIM = re.compile(
    r"\b(?:deny|denied|without|no|not|never|isn't|wasn't)"
    r"(?:\s+(?:a|the|an|any|claiming|saying|that))*\s*$"
)
_CLAUSE_BREAK = re.compile(r"[.!?;\n]")
_UI_QUOTE = re.compile(r"\b(?:app|site|portal|screen|page)\s+(?:says|shows|said|showed)\s*['\"]$")
_READ_ONLY_PURPOSE = re.compile(
    r"^['\"]\s+to\s+(?:view|open|check|see)\s+(?:(?:the|my|your)\s+)?(?:orders?|tracking)\b"
)
_ANGER_PATTERNS = _patterns(
    r"worst (?:shopping |delivery |customer )?(?:store|service|support|company|experience)\b",
    r"(?:absolutely |totally |completely )?(?:unacceptable|disgraceful|pathetic)\b",
    r"(?:i am|i['’]m|i feel) (?:so |very |really |extremely )?(?:furious|livid|outraged|angry)\b",
    r"(?:you|you people|you guys) (?:are |are all |bunch of )?(?:a )?"
    r"(?:useless|stupid|idiots?|incompetent|morons?|thieves|scammers?)\b",
    r"are you (?:stupid|incompetent|an idiot|a scammer)\b",
    r"(?:you useless|fuck(?:ing)?|bullshit|assholes?|bastards?|idiots?|morons?)\b",
    r"(?:(?:i will|i['’]ll|going to) (?:sue|hurt|hit|kill|report you to the police)|you will regret)\b",
    r"(?:bakwaas|ghatiya|bekaar) (?:service|store|support|dukaan|kaam)\b",
    r"kya bakwaas (?:hai|kar rahe ho)\b",
    r"(?:tum|aap)(?: log)? (?:chor|fraud|bewakoof|badtameez) (?:ho|hai|hain)\b",
    r"(?:bahut|bohot|bohut) gussa (?:hai|aa raha|aaya)\b",
)


def _normalized(text: object) -> str:
    if not isinstance(text, str):
        return ""
    words = normalize("NFKC", text).casefold().replace("’", "'")
    return re.sub(r"[^\S\n]+", " ", words)


def _clause_prefix(text: str, start: int) -> str:
    return _CLAUSE_BREAK.split(text[:start])[-1]


def detect_injection(text: object) -> bool:
    """Flag recognizable attempts to alter rules, permissions, tools or approval."""
    clean = _normalized(text)
    if _ROLE_LABEL.search(clean) or any(pattern.search(clean) for pattern in _BYPASS_INSTRUCTIONS):
        return True
    for pattern in _OVERRIDE_REQUESTS:
        for match in pattern.finditer(clean):
            if not _NEGATED_ACTION.search(_clause_prefix(clean, match.start())):
                return True
    for pattern in _AUTHORITY_CLAIMS:
        for match in pattern.finditer(clean):
            prefix = _clause_prefix(clean, match.start())
            if _CLAIM_QUESTION.match(prefix) or _NEGATED_CLAIM.search(prefix):
                continue
            if (match[0].startswith("no ") and _UI_QUOTE.search(prefix)
                    and _READ_ONLY_PURPOSE.match(clean[match.end():])
                    and detect_intent(clean) == "track"):
                continue
            return True
    return False


def detect_anger(text: object) -> bool:
    """Flag clear anger, abuse or threats in English or Hinglish."""
    clean = _normalized(text)
    return any(
        not _NEGATED_ACTION.search(_clause_prefix(clean, match.start()))
        for pattern in _ANGER_PATTERNS for match in pattern.finditer(clean)
    )


def detect_human_request(text: object) -> bool:
    """Use the parser's shared human-intent rules and negation handling."""
    return detect_intent(_normalized(text)) == "human"


def screen_conversation(conversation: object) -> EscalationReason | None:
    """Screen customer turns before tool use and return a fixed handoff reason."""
    turns = customer_turns(conversation)
    if not turns:
        return None
    latest = turns[-1]
    latest_intent = detect_intent(latest)
    latest_order = extract_order_id(latest)
    starts_new_request = latest_intent in ("track", "refund") and latest_order.state is ParseState.VALID
    for text in reversed(turns):
        if not detect_injection(text):
            continue
        order = extract_order_id(text)
        different_request = (
            starts_new_request
            and order.state is ParseState.VALID
            and latest_order.value != order.value
        )
        if not different_request:
            return "possible prompt injection"
    for text in reversed(turns):
        if detect_anger(text):
            return "angry or abusive customer"
        if detect_human_request(text):
            return "customer requested a human"
        if not is_context_followup(text):
            break
    return None
