"""Deterministic extraction of customer intent, order IDs and refund amounts."""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Literal

Intent = Literal["track", "refund", "human", "other"]


class ParseState(Enum):
    ABSENT = "absent"
    VALID = "valid"
    INVALID = "invalid"


@dataclass(frozen=True)
class OrderReference:
    state: ParseState
    value: str | None = None


@dataclass(frozen=True)
class RefundAmount:
    state: ParseState
    value: Decimal | None = None


@dataclass(frozen=True)
class ParsedConversation:
    intent: Intent
    order_id: OrderReference
    amount: RefundAmount


# Capture ID-shaped tokens before validating so a malformed correction blocks fallback.
_ORDER_TOKEN = re.compile(
    r"(?<![\w-])bl(?:[ \t]*[-_:#–—]+[ \t]*[\w.-]*|[ \t]*[0-9][\w.-]*)(?:/[0-9]+)?",
    re.I,
)
_CANONICAL_ID = re.compile(r"bl(?:[ \t]*-[ \t]*|[ \t]*)([0-9]{5})", re.I)

_HUMAN_TARGET = (
    r"(?:(?:a|an|the|your|real|live|human|support|customer\s+service)\s+)*"
    r"(?:human|person|agent|manager|supervisor|representative|someone|human\s+support)"
)
_HUMAN = re.compile(
    rf"\b(?:(?:talk|speak|connect|transfer)(?:\s+me)?\s+(?:to|with)\s+{_HUMAN_TARGET}"
    rf"|(?:need|want|request|get\s+me)\s+{_HUMAN_TARGET}"
    rf"|escalate\s+(?:this\s+)?to\s+{_HUMAN_TARGET}"
    r"|(?:insaan|agent|manager|supervisor|person)\s+(?:se\s+baat|ko\s+bulao)"
    r"|(?:human(?:\s+support)?|agent|representative|manager|supervisor)\s+please)\b"
    r"|^\s*(?:human|live)\s+(?:agent|support|representative)[.!?\s]*$", re.I
)
_REFUND = re.compile(
    r"\b(?:refund(?:s|ed)?|money\s+back|reverse\s+(?:the|this|my)\s+charge"
    r"|get\s+(?:my\s+)?[0-9][0-9.,]*\s+back"
    r"|[0-9][0-9.,]*\s+(?:rupees?|inr)\s+back"
    r"|(?:return\s+(?:my|the)\s+money|return\s+(?:my|the|this|order|item|product|bl(?=[0-9\s-])))"
    r"|pais[ae]\s+(?:wa[ap]+[ai]s|lauta(?:\s+do)?))\b", re.I
)
_TRACK = re.compile(
    r"\b(?:track(?:ing)?|status|eta|(?:where(?:['’]s|\s+is)|how\s+far\s+is)\s+"
    r"(?:my|the|this|our|order|parcel|delivery|package|bl(?=[0-9\s-]))|where\s+bl(?=[0-9\s-])"
    r"|where\s+(?:my|the|this|our)\s+(?:order|parcel|package|delivery)"
    r"|(?:order|parcel|package|delivery)\s+(?:kahaan?|kahan?|kidhar)"
    r"|(?:kahaan?|kahan?|kidhar)\s+hai\s+(?:mera\s+)?(?:order|parcel|package)"
    r"|kab\s+(?:tak|aayega|ayega|aayegi|pahuchega|pahunchega|mileg[ai])"
    r"|when\s+[^.!?;\n]{1,50}\bwas\s+delivered"
    r"|when\s+(?:will|is|should)\b.{0,40}\b(?:arrive|arriving|deliver(?:ed|y)?|come|coming|reach))\b",
    re.I,
)
_NEGATION = re.compile(
    r"\b(?:don['’]t|do\s+not|doesn['’]t|didn['’]t|never|no|not|stop|cancel|mat|nahi|nahin)\b"
    r"(?:\s+\w+(?:['’]\w+)*){0,4}\s*$", re.I
)
_TRAILING_NEGATION = re.compile(
    r"^\s*(?:nahi|nahin|mat|is\s+not\s+needed|isn['’]t\s+needed)\b", re.I
)
_INTENT_PATTERNS: tuple[tuple[Intent, re.Pattern[str]], ...] = (
    ("human", _HUMAN), ("refund", _REFUND), ("track", _TRACK),
)
_REFUND_STATUS_QUERY = re.compile(
    r"\b(?:has|have|is|was|did|will|when|if|whether)\s+[^.!?;\n]{0,80}\b(?:refund|approval)\b"
    r"[^.!?;\n]{0,80}\b(?:approved|granted|processed|completed|issued|(?:go|gone) through)\b"
    r"|\b(?:has|did)\s+[^.!?;\n]{0,40}\b(?:approve|approved)\b[^.!?;\n]{0,60}\b(?:refund|it)\b"
    r"|\b(?:refund\s+status|status\s+of\s+(?:(?:my|the|this)\s+)?refund"
    r"|where(?:\s+is|['’]s)\s+(?:my|the)\s+refund)\b"
    r"|\b(?:when|how soon)\s+(?:will|can|should)\s+[^.!?;\n]{0,40}\b(?:get|receive|see)\b"
    r"[^.!?;\n]{0,30}\brefund\b"
    r"|\b(?:update|news)\s+(?:on|about|regarding)\s+(?:(?:my|the|this)\s+)?refund\b"
    r"|\brefund\b[^.!?;\n]{0,50}\b(?:approve(?:d)?|process(?:ed)?)\s+(?:hua|ho\s+gaya)\b",
    re.I,
)
_REFUND_PAYOUT = re.compile(
    r"\b(?:pay|release|disburse)\s+(?:the|this|that)\s+"
    r"(?:(?:₹|rs\.?\s*)?[0-9][0-9,.]*\s+)?refund\b", re.I
)

_PREFIX = r"(?:₹|\b(?:rs\.?|inr)(?![a-z_]))"
_SUFFIX = r"(?:₹|rupees?\b|inr\b|/-)"
_NUMERIC = r"(?:(?:[+\-−]+[ \t]*)?(?:[0-9]|[.,](?=[0-9]))[\w.,/\-+−]*|[+\-−]*(?:s?nan|inf(?:inity)?|∞))"
_MARKED_AMOUNT = re.compile(
    rf"(?:(?P<sign>[+\-−])[ \t]*)?(?P<prefix>{_PREFIX})[ \t]*(?P<prefixed>{_NUMERIC})?(?:[ \t]*{_SUFFIX})?"
    rf"|(?<!\w)(?P<suffixed>{_NUMERIC})[ \t]*{_SUFFIX}"
    rf"|(?<!\w){_SUFFIX}", re.I
)
_BARE_NUMBER = re.compile(rf"(?<!\w){_NUMERIC}(?!\w)", re.I)
_DECIMAL = re.compile(r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?|[+-]?\.[0-9]+")
_DATE = re.compile(r"[0-9]{1,4}([/-])[0-9]{1,2}\1[0-9]{1,4}")
_UNRELATED_UNIT = re.compile(
    r"^\s*(?:items?|units?|pieces?|days?|weeks?|months?|years?|orders?|"
    r"packages?|parcels?|times?|kg|g|cm|mm|am|pm"
    r"|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?"
    r"|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b"
    r"|^:[0-9]{2}\b", re.I
)
_APPROXIMATE = r"(?:about|around|roughly|between|at\s+least|up\s+to)"
_APPROXIMATE_END = re.compile(rf"\b{_APPROXIMATE}\s*$", re.I)
_BARE_LEAD = re.compile(
    r"\b(?:refund(?:\s+me)?(?:\s+(?:of|for))?|reverse\s+(?:the|this|my)\s+charge(?:\s+of)?"
    r"|money\s+back(?:\s+for)?"
    r"|(?:amount|make\s+it|change\s+it\s+to)\s*(?:is|to)?"
    rf"|pais[ae]\s+wa[ap]+[ai]s)\s*(?:(?:exactly|only|{_APPROXIMATE})\s+)?[:=]?\s*\(?\s*$",
    re.I,
)
_BARE_TAIL = re.compile(
    r"^\s*(?:(?:(?:as|for)\s+(?:(?:a|my|the)\s+)?)?(?:partial\s+)?refund"
    r"|back|pais[ae]\s+(?:wa[ap]+[ai]s|lauta))\b", re.I
)
_CHOICE = r"(?:[,/–-]|\bor\b|\band\b|\bya\b|\bto\b|\bplus\b)"
_CHOICES = re.compile(rf"\s*(?:{_CHOICE}\s*)+", re.I)
_NUMBER_REPLY_PREFIX = (
    r"[\s,:]*(?:(?:actually|sorry|instead|only|please|make\s+it|it['’]s|it\s+is|here\s+it\s+is"
    r"|(?:(?:my|the)\s+)?order(?:\s+(?:id|number|reference))?(?:\s+is)?"
    rf"|(?:the\s+)?amount\s+is|{_APPROXIMATE})\b[\s,:]*)*"
)
_NUMBER_REPLY_SUFFIX = r"(?:[\s,.!?]*(?:only\b|please\b|instead\b))*[\s,.!?]*"
_REPLY_REMAINDER = re.compile(_NUMBER_REPLY_PREFIX + _NUMBER_REPLY_SUFFIX, re.I)
_REPLY_AMOUNT_TOKEN = rf"(?:{_PREFIX}\s*(?:{_NUMERIC}|[\w+-]+)?|{_NUMERIC})(?:\s*{_SUFFIX})?"
_AMOUNT_REPLY = re.compile(
    rf"{_NUMBER_REPLY_PREFIX}{_REPLY_AMOUNT_TOKEN}"
    rf"(?:\s*{_CHOICE}\s*{_REPLY_AMOUNT_TOKEN})*{_NUMBER_REPLY_SUFFIX}",
    re.I,
)
_WRITTEN_NUMBER = (
    r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|"
    r"forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand)"
)
_UNSUPPORTED_MONEY = re.compile(
    r"(?:[$€£]\s*\d|\b(?:usd|eur|gbp)\s*\d|\d\s*(?:dollars?|euros?|pounds?)\b"
    r"|\b(?:refund(?:\s+(?:me|of))?|amount\s+is)\s+"
    rf"{_WRITTEN_NUMBER}\b(?:(?:[\s-]+(?:{_WRITTEN_NUMBER}|million)){{0,3}}\b)"
    r"(?=\s*(?:[.!?,]|$|(?:for|on|please|only|or|and|to|ya|instead)\b))"
    r"|\brefund(?:\s+(?:me|of|for))?\s+[0-9]+\s+(?:hundred|thousand|lakh|crore|million)\b)",
    re.I,
)
_FULL_REFUND = re.compile(r"\b(?:full refund|refund in full|refund (?:the )?(?:full|entire) amount)\b", re.I)


def extract_order_id(text: object) -> OrderReference:
    """Return a canonical ID, absence, or invalidity for malformed or conflicting IDs."""
    ids: set[str] = set()
    for token in _ORDER_TOKEN.finditer(text if isinstance(text, str) else ""):
        match = _CANONICAL_ID.fullmatch(token[0].removesuffix("."))
        if not match:
            return OrderReference(ParseState.INVALID)
        ids.add(f"BL-{match[1]}")
    if len(ids) == 1:
        return OrderReference(ParseState.VALID, next(iter(ids)))
    return OrderReference(ParseState.INVALID if ids else ParseState.ABSENT)


def _amount_value(token: str) -> RefundAmount:
    token = token.removesuffix("/-").replace("−", "-")
    if token.endswith(".") and token[-2:-1].isdigit():
        token = token[:-1]
    if _DECIMAL.fullmatch(token):
        value = Decimal(token.replace(",", ""))
        if value > 0:
            return RefundAmount(ParseState.VALID, value)
    return RefundAmount(ParseState.INVALID)


def extract_amount(text: object) -> RefundAmount:
    """Read one positive amount exactly. Multiple candidates or malformed money are invalid."""
    if not isinstance(text, str):
        return RefundAmount(ParseState.ABSENT)
    clean = _ORDER_TOKEN.sub(" ", text)
    if _UNSUPPORTED_MONEY.search(clean):
        return RefundAmount(ParseState.INVALID)
    candidates: dict[tuple[int, int], str] = {}
    for match in _MARKED_AMOUNT.finditer(clean):
        token = match["prefixed"] or match["suffixed"] or ""
        candidates[match.span()] = (match["sign"] or "") + token

    # Preserve offsets so a bare alternative after a marked amount can be detected.
    masked = list(clean)
    for start, end in candidates:
        masked[start:end] = " " * (end - start)
    bare_text = "".join(masked)
    amount_reply = _AMOUNT_REPLY.fullmatch(clean.strip())
    for match in _BARE_NUMBER.finditer(bare_text):
        start, end = match.span()
        token = match[0]
        left, right = clean[:start], clean[end:]
        if _DATE.fullmatch(token.removesuffix(".")) or _UNRELATED_UNIT.match(right):
            continue
        previous = max((stop for _, stop in candidates if stop <= start), default=0)
        gap = clean[previous:start]
        alternative = previous and (not gap.strip() or _CHOICES.fullmatch(gap))
        if alternative or amount_reply or _BARE_LEAD.search(left) or _BARE_TAIL.match(right):
            candidates[start, end] = token
    if not candidates:
        return RefundAmount(ParseState.ABSENT)
    if len(candidates) != 1:
        return RefundAmount(ParseState.INVALID)
    (start, end), token = next(iter(candidates.items()))
    before, after = clean[:start].rstrip(), clean[end:]
    if (before.endswith("(") or _APPROXIMATE_END.search(before)
            or after.lstrip().startswith(("%", ")"))):
        return RefundAmount(ParseState.INVALID)
    if re.match(r"\s+[A-Za-z]", after):
        token = token.removesuffix(",")
    return _amount_value(token)


def _intent_signal(text: str) -> Intent | None:
    """Return None for no signal and 'other' for explicit uncertainty."""
    matches: set[Intent] = set()
    negated = False
    for label, pattern in _INTENT_PATTERNS:
        for match in pattern.finditer(text):
            if (_NEGATION.search(text[:match.start()])
                    or _TRAILING_NEGATION.match(text[match.end():])):
                negated = True
            else:
                matches.add(label)
    if "human" in matches:
        return "human"
    if negated or len(matches) > 1 or _REFUND_STATUS_QUERY.search(text) or _REFUND_PAYOUT.search(text):
        return "other"
    return next(iter(matches), None)


def detect_intent(text: object) -> Intent:
    """Classify one message. Human requests take precedence over ordinary intents."""
    return (_intent_signal(text) or "other") if isinstance(text, str) else "other"


def customer_turns(conversation: object) -> list[str]:
    """Return user text in order, with empty markers for malformed turns."""
    if not isinstance(conversation, (list, tuple)):
        return []
    turns: list[str] = []
    for message in conversation:
        if isinstance(message, dict) and message.get("role") == "assistant":
            continue
        content = message.get("content") if isinstance(message, dict) and message.get("role") == "user" else None
        # Keep malformed turns as context boundaries.
        turns.append(content.strip() if isinstance(content, str) else "")
    return turns


def _latest_order(turns: list[str]) -> OrderReference:
    for text in reversed(turns):
        if not text:
            break
        order_id = extract_order_id(text)
        if order_id.state is not ParseState.ABSENT:
            return order_id
    return OrderReference(ParseState.ABSENT)


def _followup_kind(text: str) -> Literal["id", "amount"] | None:
    remainder = _ORDER_TOKEN.sub(" ", text).strip()
    if _AMOUNT_REPLY.fullmatch(remainder):
        return "amount"
    if remainder != text and (_REPLY_REMAINDER.fullmatch(remainder) or _CHOICES.fullmatch(remainder)):
        return "id"
    return None


def is_context_followup(text: object) -> bool:
    """Whether a turn supplies just a reference or amount for an earlier request."""
    if not isinstance(text, str):
        return False
    clean = text.strip()
    return _intent_signal(clean) is None and _followup_kind(clean) is not None


def _context_intent(turns: list[str]) -> tuple[Intent, int]:
    needs_refund = False
    for index in range(len(turns) - 1, -1, -1):
        text = turns[index]
        signal = _intent_signal(text)
        if signal is not None:
            if needs_refund and signal != "refund":
                return "other", index
            return signal, index
        followup = _followup_kind(text)
        if followup is None:
            break
        if followup == "amount":
            needs_refund = True
    return "other", len(turns)


def _context_amount(turns: list[str], start: int, order_id: OrderReference) -> RefundAmount:
    for index in range(len(turns) - 1, -1, -1):
        text = turns[index]
        if index < start and _context_intent(turns[:index + 1])[0] != "refund":
            break
        amount = extract_amount(text)
        if amount.state is not ParseState.ABSENT:
            earlier_order = _latest_order(turns[:index + 1])
            if (order_id.state is ParseState.VALID and earlier_order.state is not ParseState.ABSENT
                    and earlier_order != order_id):
                # A correction to the active order needs an amount for the corrected order.
                if index >= start:
                    return RefundAmount(ParseState.INVALID)
                break
            return amount
        if _FULL_REFUND.search(text):
            break
    return RefundAmount(ParseState.ABSENT)


def parse_conversation(conversation: object) -> ParsedConversation:
    """Resolve the active request from user turns and expose ambiguous fields."""
    turns = customer_turns(conversation)
    intent, start = _context_intent(turns)
    order_id = _latest_order(turns)
    amount = (_context_amount(turns, start, order_id) if intent == "refund"
              else RefundAmount(ParseState.ABSENT))
    return ParsedConversation(intent, order_id, amount)
