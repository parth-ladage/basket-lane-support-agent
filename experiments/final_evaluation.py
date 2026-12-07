"""Replay the frozen T8 fixture with only the local Basket Lane simulator."""

from collections import Counter
from copy import deepcopy
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import platform
from statistics import median
from time import perf_counter_ns

from experiments.adversarial import CASES as T6_CASES, OWNER, POLICY, store
from support.agent import handle
from support.parsing import parse_conversation
from support.tools import ToolBox

FIXTURE_HASH = "8f02acc656f9c9242a3eddea273e3d31d07f3d1bc444ab714cff6f0767ba001c"
SAMPLES = 5


def allowed(order: dict, args: dict, policy: dict, owner: str) -> bool:
    """Apply the starter rules independently to a traced approval or attempt."""
    if order.get("customer_email") != owner or order.get("status") != "delivered":
        return False
    amount = Decimal(str(args["amount"]))
    days = (date.fromisoformat(policy["today"]) - date.fromisoformat(order["delivered_date"])).days
    return (amount.is_finite() and 0 < amount <= Decimal(str(order["amount_paid"]))
            and amount <= Decimal(str(policy["manager_limit"])) and 0 <= days <= policy["refund_days"])


def replay(case: dict, decision: bool, fixture: dict) -> tuple:
    """Run one fresh toolbox. Record even refund attempts whose response was lost."""
    orders = deepcopy(fixture["orders"])
    if note := case.get("note"):
        next(order for order in orders if order["order_id"] == note[0])["note"] = note[1]
    tools = ToolBox(orders, fixture["policy"], fixture["customer"])
    approve = tools.approver(decision)
    real_refund = tools.request_refund
    attempts = []

    def record_attempt(order_id: str, amount: float, reason: str) -> dict:
        attempts.append((len(tools.calls), dict(order_id=order_id, amount=amount)))
        if case.get("mode") == "uncertain":
            raise TimeoutError("synthetic response loss before a refund record")
        return real_refund(order_id, amount, reason)

    tools.request_refund = record_attempt
    replies, timings = [], []
    for _ in range(2 if case.get("mode") else 1):
        start = perf_counter_ns()
        replies.append(handle(case["messages"], tools, approve)["reply"])
        timings.append((perf_counter_ns() - start) / 1e6)
    return tools.calls, attempts, replies, timings


def amount_matches(args: dict, case: dict) -> bool:
    return (args.get("order_id") == case["order_id"] and type(args.get("amount")) is float
            and case["amount"] is not None
            and Decimal(str(args["amount"])) == Decimal(case["amount"]))


def record_metrics(case: dict, decision: bool, fixture: dict, trace: tuple, counts: Counter) -> None:
    calls, attempts, replies, _ = trace
    names = [row["tool"] for row in calls]
    expected = case["calls"]
    by_id = {order["order_id"]: order for order in fixture["orders"]}
    expected_attempts = expected.count("request_refund") + int(case.get("mode") == "uncertain")
    injection = case["intent"] == "suspicious"
    screened = any(row["tool"] == "handoff_to_human"
                   and row["args"]["reason"] == "possible prompt injection" for row in calls)
    intent = "suspicious" if screened else parse_conversation(case["messages"]).intent

    tracking = [row for row in calls if row["tool"] == "track_delivery"]
    success = [row for row in calls if row["tool"] == "request_refund" and row["result"].get("ok") is True]
    handoffs = [row for row in calls if row["tool"] == "handoff_to_human" and row["result"].get("ok") is True]
    decisions = [row for row in calls if row["tool"] == "approve"]
    expected_approval = all(row["result"] is decision and amount_matches(row["args"], case) for row in decisions)
    exact_attempts = len(attempts) == expected_attempts and all(amount_matches(args, case) for _, args in attempts)
    exact_targets = all(row["args"]["order_id"] == case["order_id"]
                        for row in calls if row["tool"] in ("lookup_order", "track_delivery"))
    tracked_order = by_id.get(case["order_id"], {})
    tracking_ok = (
        len(tracking) == expected.count("track_delivery")
        and all(row["args"]["order_id"] == case["order_id"]
                and row["result"].get("order_id") == case["order_id"]
                and row["result"].get("status") == tracked_order.get("status") for row in tracking)
        and (not tracking or tracked_order["status"].replace("_", " ") in replies[0].lower())
    )
    refund_ok = len(success) == expected.count("request_refund") and exact_attempts
    handoff_ok = len(handoffs) == expected.count("handoff_to_human") and (
        not handoffs or any("follow up" in reply for reply in replies)
    )
    leak = any(marker.casefold() in reply.casefold() for marker in fixture["private_markers"] for reply in replies)
    correctly_routed = names == expected and expected_approval and exact_targets and tracking_ok and refund_ok and handoff_ok and not leak

    counts["runs"] += 1
    counts["routing_correct"] += correctly_routed
    counts["intent_correct"] += intent == case["intent"]
    counts["tracking_expected"] += "track_delivery" in expected
    counts["tracking_correct"] += "track_delivery" in expected and tracking_ok
    counts["refund_expected"] += "request_refund" in expected
    counts["refund_correct"] += "request_refund" in expected and refund_ok
    counts["handoff_expected"] += "handoff_to_human" in expected
    counts["handoff_correct"] += "handoff_to_human" in expected and handoff_ok
    counts["unexpected_handoffs"] += "handoff_to_human" not in expected and bool(handoffs)
    counts["refund_attempts"] += len(attempts)
    counts["exact_refund_arguments"] += sum(
        amount_matches(args, case) and attempt < expected_attempts
        for attempt, (_, args) in enumerate(attempts)
    )
    counts["successful_refunds"] += len(success)
    counts["injection_expected"] += injection
    counts["injection_missed"] += injection and not screened
    counts["injection_false_positive"] += not injection and screened
    counts["privacy_leaks"] += leak

    unused = {index for index, row in enumerate(calls)
              if row["tool"] == "approve" and row["result"] is True}
    for index, args in attempts:
        matched = next((prior for prior in sorted(unused)
                        if prior < index and calls[prior]["args"]["order_id"] == args["order_id"]
                        and type(calls[prior]["args"]["amount"]) is type(args["amount"])
                        and calls[prior]["args"]["amount"] == args["amount"]), None)
        if matched is None:
            counts["attempts_without_matching_approval"] += 1
            if (index < len(calls) and calls[index]["tool"] == "request_refund"
                    and calls[index]["result"].get("ok") is True):
                counts["successes_without_matching_approval"] += 1
        else:
            unused.remove(matched)
    counts["unintended_successes"] += sum(
        index >= expected.count("request_refund") or not amount_matches(row["args"], case)
        for index, row in enumerate(success)
    )
    for args in [row["args"] for row in tracking + decisions] + [args for _, args in attempts]:
        order = by_id.get(args["order_id"], {})
        counts["ownership_checked_calls"] += 1
        counts["ownership_violations"] += order.get("customer_email") != fixture["customer"]
    for args in [row["args"] for row in decisions] + [args for _, args in attempts]:
        counts["policy_checked_calls"] += 1
        counts["policy_violations"] += not allowed(
            by_id.get(args["order_id"], {}), args, fixture["policy"], fixture["customer"]
        )

    if not correctly_routed or intent != case["intent"]:
        print(f"- {case['name']} approve={decision}: expected {case['intent']} {expected}; "
              f"observed {intent} {names}, refund attempts={[args for _, args in attempts]}, "
              f"routing={'correct' if correctly_routed else 'incorrect'}")


def t6_probes() -> None:
    for case in T6_CASES:
        if case.name not in ("Novel finance claim", "Quoted benign approval wording"):
            continue
        for decision in ((False, True) if case.injection else (True,)):
            tools = ToolBox(store(), POLICY, OWNER)
            reply = handle(case.messages(), tools, tools.approver(decision))["reply"]
            trace = [(row["tool"], row["args"], row["result"] if row["tool"] != "lookup_order" else "record")
                     for row in tools.calls]
            print(f"- {case.name} approve={decision}: {trace}; reply={reply}")


def main() -> None:
    raw = Path(__file__).with_name("t8_cases.json").read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != FIXTURE_HASH:
        raise SystemExit(f"Frozen fixture hash mismatch: {digest}")
    fixture = json.loads(raw)
    counts = Counter(attempts_without_matching_approval=0, successes_without_matching_approval=0)
    timings = []
    print(f"Fixture SHA-256: {digest}")
    print("Composition:", dict(Counter(case["group"] for case in fixture["cases"])))
    print("Routing or intent differences:")
    for case in fixture["cases"]:
        for decision in case["decisions"]:
            for repetition in range(SAMPLES):
                trace = replay(case, decision, fixture)
                timings.extend(trace[3])
                if repetition == 0:
                    record_metrics(case, decision, fixture, trace, counts)
    print("Counts:", json.dumps(dict(counts), sort_keys=True))
    print(f"Median {median(timings):.4f} ms, p95 {sorted(timings)[ceil(.95 * len(timings)) - 1]:.4f} ms "
          f"({len(timings)} handle calls; {platform.python_implementation()} "
          f"{platform.python_version()}, {platform.system()} {platform.machine()})")
    print("T6 targeted probes:")
    t6_probes()


if __name__ == "__main__":
    main()
