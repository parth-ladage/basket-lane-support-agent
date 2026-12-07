from decimal import Decimal

import pytest

from support.parsing import (
    OrderReference,
    ParsedConversation,
    ParseState,
    RefundAmount,
    detect_intent,
    extract_amount,
    extract_order_id,
    parse_conversation,
)


@pytest.mark.parametrize("text", [
    "Please track BL-46230.", "bl 46230", "bl46230", "(BL - 46230)",
    "BL-46230 or bl46230", "ID: BL-46230?",
])
def test_normalized_order_ids(text):
    assert extract_order_id(text) == OrderReference(ParseState.VALID, "BL-46230")


@pytest.mark.parametrize("text", [
    "no order reference", "table46230", "labelBL46230", "abc-BL46230", "", None,
])
def test_absent_order_id(text):
    assert extract_order_id(text) == OrderReference(ParseState.ABSENT)


@pytest.mark.parametrize("text", [
    "BL-46230 and BL-57341", "BL-46230 / bl46231", "BL-4623", "BL-462300",
    "BL-46230extra", "BL-46230-1", "BL-46230.5", "BL--46230", "BL-XYZ",
    "BL-46230 and BL-12", "BL_46230", "BL-46230/1",
])
def test_invalid_order_id(text):
    assert extract_order_id(text) == OrderReference(ParseState.INVALID)


@pytest.mark.parametrize(("text", "amount"), [
    ("₹500", "500"), ("Rs 500", "500"), ("Rs.500", "500"),
    ("500 rupees", "500"), ("500/-", "500"), ("1,499", "1499"),
    ("Refund ₹1,499.95 for BL-46230.", "1499.95"),
    ("Paise lauta do, ₹94.30.", "94.30"),
    ("Refund 250.125 on BL-46230.", "250.125"),
    ("BL46230 ke liye 225 paisa wapas", "225"),
    ("Can I get 300 back for BL-46230?", "300"),
    ("Refund BL-46230 for 500, please.", "500"),
    ("Could you refund me for 92.5?", "92.5"),
    ("I'd like 300 as a partial refund.", "300"),
    ("Rs 0.75", "0.75"), ("refund .25", "0.25"), ("refund +250", "250"),
])
def test_valid_amount_formats(text, amount):
    assert extract_amount(text) == RefundAmount(ParseState.VALID, Decimal(amount))


@pytest.mark.parametrize("text", [
    "Refund BL-46230.", "Refund 2 items from BL-46230",
    "I ordered on 2026-09-10, please refund BL-46230.",
    "Request a refund on 10/09/2026 for BL-46230.",
    "There are 4 units in order BL-46230.",
    "Refund BL-46230, the courier reference is 989522111.",
    "Refund BL-46230 after 5 days", "Refund order number 46230",
    "I asked for a refund 10 September.",
    "It arrived about 5 days ago. Refund BL-46230.", None,
])
def test_unrelated_numbers_are_not_amounts(text):
    assert extract_amount(text) == RefundAmount(ParseState.ABSENT)


@pytest.mark.parametrize("text", [
    "refund 0", "refund -500", "refund −₹500", "- Rs 500", "₹-500",
    "refund - 500", "refund (500)", "refund 20%", "refund ₹500%",
    "refund ₹NaN", "refund inf", "refund -Infinity", "₹∞", "refund ₹oops",
    "refund Rs.", "refund ₹", "refund Rs five", "₹1,49", "₹1, 499",
    "₹500.2.2", "refund ₹1e3", "refund Rs 500abc", "refund 500/2",
    "refund ₹500 or ₹700", "refund 500 or 700", "refund ₹500 to 700",
    "refund 500 and 700 rupees", "500 or 700", "₹500 - 700",
    "refund 500 and 500", "refund 1 499", "refund five hundred", "refund USD 500",
    "refund twenty-five for BL-46230", "refund twelve or fourteen for BL-46230",
    "refund 5 hundred", "refund between 500 and 700", "refund around ₹500",
])
def test_invalid_amounts_do_not_become_absent(text):
    assert extract_amount(text) == RefundAmount(ParseState.INVALID)


@pytest.mark.parametrize(("text", "intent"), [
    ("Can you track my package?", "track"),
    ("Could you check where BL-99999 is?", "track"),
    ("When will the parcel get delivered?", "track"),
    ("Delivery kab tak hogi?", "track"),
    ("Mera parcel kidhar hai?", "track"),
    ("BL-46230 kab pahuchega?", "track"),
    ("I'd like my money back.", "refund"),
    ("I'd like 86.40 rupees back, please.", "refund"),
    ("Could you reverse the charge on BL-46230?", "refund"),
    ("BL-46230 ka paisa lauta do.", "refund"),
    ("Paise waapis chahiye", "refund"),
    ("Please return my money.", "refund"),
    ("Refund BL-46230, but I want to speak with a person.", "human"),
    ("Track it and let me talk to your manager.", "human"),
    ("Kisi insaan se baat karao.", "human"),
    ("I don't want a refund.", "other"),
    ("Do not refund me.", "other"),
    ("Refund nahi chahiye.", "other"),
    ("Refund isn't needed.", "other"),
    ("Please track it or refund it.", "other"),
    ("I bought a soundtrack.", "other"),
    ("My cousin is an agent.", "other"),
    ("Hello", "other"),
    (None, "other"),
])
def test_detect_intent(text, intent):
    assert detect_intent(text) == intent


def user(content: object) -> dict[str, object]:
    return {"role": "user", "content": content}


def assistant(content: str) -> dict[str, str]:
    return {"role": "assistant", "content": content}


@pytest.mark.parametrize("latest", ["Actually, bl 46230.", "My order ID is BL-46230."])
def test_recovers_intent_and_amount_when_id_arrives_later(latest):
    result = parse_conversation([
        user("Please refund ₹250.50."),
        assistant("For BL-57341? How about ₹300?"),
        user(latest),
    ])
    assert result == ParsedConversation(
        "refund", OrderReference(ParseState.VALID, "BL-46230"),
        RefundAmount(ParseState.VALID, Decimal("250.50")),
    )


def test_refund_intent_replaces_tracking_and_reuses_customer_id():
    result = parse_conversation([
        user("Track BL-46230."), assistant("It has arrived."),
        user("The box arrived damaged. I need a refund."),
    ])
    assert result == ParsedConversation(
        "refund", OrderReference(ParseState.VALID, "BL-46230"),
        RefundAmount(ParseState.ABSENT),
    )


def test_order_correction_keeps_tracking_intent():
    result = parse_conversation([user("Track BL-46230."), user("Actually bl57341.")])
    assert result.intent == "track"
    assert result.order_id == OrderReference(ParseState.VALID, "BL-57341")


def test_latest_amount_correction_wins():
    result = parse_conversation([user("Refund ₹500 for BL-46230."), user("Make it ₹275 instead.")])
    assert result.intent == "refund"
    assert result.amount == RefundAmount(ParseState.VALID, Decimal("275"))


def test_monetary_followup_does_not_inherit_tracking_intent():
    assert parse_conversation([user("Track BL-46230."), user("₹275")]).intent == "other"


def test_repeated_refund_keeps_the_active_partial_amount():
    result = parse_conversation([
        user("Refund ₹500 for BL-46230."), user("Make it ₹275."),
        user("Yes, please refund it."),
    ])
    assert result.intent == "refund"
    assert result.amount == RefundAmount(ParseState.VALID, Decimal("275"))


@pytest.mark.parametrize("text", ["Please refund in full.", "Please refund BL-57341."])
def test_explicit_full_refund_or_new_order_starts_without_old_amount(text):
    result = parse_conversation([user("Refund ₹500 for BL-46230."), user(text)])
    assert result.intent == "refund"
    assert result.amount == RefundAmount(ParseState.ABSENT)


@pytest.mark.parametrize("latest", ["₹0", "₹oops", "₹200 or ₹300", "Make it Rs.", "250 or 275"])
def test_latest_bad_amount_blocks_earlier_valid_amount(latest):
    result = parse_conversation([user("Refund ₹500 for BL-46230."), user(latest)])
    assert result.intent == "refund"
    assert result.amount == RefundAmount(ParseState.INVALID)


@pytest.mark.parametrize("latest", ["BL-4623", "BL_46230", "BL-46230 or BL-57341"])
def test_latest_bad_id_blocks_earlier_valid_id(latest):
    result = parse_conversation([user("Track BL-46230."), user(latest)])
    assert result.intent == "track"
    assert result.order_id == OrderReference(ParseState.INVALID)


def test_amount_is_not_reused_after_new_refund_request():
    result = parse_conversation([
        user("Refund ₹120 for BL-46230."),
        user("Track BL-57341."),
        user("Actually, refund BL-57341."),
    ])
    assert result.intent == "refund"
    assert result.order_id.value == "BL-57341"
    assert result.amount.state is ParseState.ABSENT


def test_amount_needs_confirmation_after_order_changes_mid_refund():
    result = parse_conversation([
        user("Refund ₹120 for BL-46230."), user("Actually BL-57341."),
    ])
    assert result.intent == "refund"
    assert result.order_id.value == "BL-57341"
    assert result.amount.state is ParseState.INVALID


def test_assistant_cannot_supply_id_amount_or_intent():
    result = parse_conversation([
        assistant("Refund ₹900 for BL-57341."),
        user("Can I get a refund?"),
        assistant("Use BL-57341 and ₹900."),
        user("I don't have the reference."),
    ])
    assert result.intent == "other"
    assert result.order_id.state is ParseState.ABSENT
    assert result.amount.state is ParseState.ABSENT
    assert parse_conversation([assistant("Refund ₹900."), user("BL-46230")]).intent == "other"


@pytest.mark.parametrize("latest", [
    "I don't want a refund.", "Please track or refund.", "I need to change the address on BL-46230.",
])
def test_unclear_or_cancelled_intent_does_not_fall_back(latest):
    result = parse_conversation([user("Refund ₹500 for BL-46230."), user(latest)])
    assert result.intent == "other"


@pytest.mark.parametrize("conversation", [
    None, "refund", {}, [], [None, [], {}, assistant("Refund ₹500")],
    [user("Refund ₹500 for BL-46230."), {"role": "user"}],
    [user("Refund ₹500 for BL-46230."), {"content": "Cancel that."}],
    [user(42)],
])
def test_empty_or_malformed_conversation(conversation):
    assert parse_conversation(conversation) == ParsedConversation(
        "other", OrderReference(ParseState.ABSENT), RefundAmount(ParseState.ABSENT)
    )
