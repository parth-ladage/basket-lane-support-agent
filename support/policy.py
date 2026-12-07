"""Pure refund eligibility checks for Basket Lane."""
from __future__ import annotations

from datetime import date
from decimal import Decimal


def _email(value: object) -> str:
    """Normalize customer identifiers the same way as the starter toolbox."""
    return value.strip().lower() if isinstance(value, str) else ""


def store_date(value: object) -> date | None:
    """Read a date in the starter store's YYYY-MM-DD format."""
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def money_value(value: object) -> Decimal | None:
    """Convert finite numbers for decimal comparison without rounding."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    amount = Decimal(str(value)) if isinstance(value, float) else Decimal(value)
    return amount if amount.is_finite() else None


def owns_order(order: dict, customer: object) -> bool:
    """Match a nonempty signed-in identity to the stored order owner."""
    signed_in = _email(customer)
    return bool(signed_in) and _email(order.get("customer_email")) == signed_in


def check_refund(
    order: object, amount: object, customer: object, policy: object
) -> tuple[bool, str]:
    """Return eligibility and a reason using only validated store fields."""
    if not isinstance(order, dict):
        return False, "invalid order data"
    if not isinstance(policy, dict):
        return False, "invalid policy data"

    if not owns_order(order, customer):
        return False, "order does not belong to customer"
    if order.get("status") != "delivered":
        return False, "order is not delivered"

    delivered = store_date(order.get("delivered_date"))
    if delivered is None:
        return False, "invalid delivery date"
    today = store_date(policy.get("today"))
    if today is None:
        return False, "invalid policy date"
    refund_days = policy.get("refund_days")
    if type(refund_days) is not int or refund_days < 0:
        return False, "invalid refund window"

    days_since_delivery = (today - delivered).days
    if days_since_delivery < 0:
        return False, "delivery date is in the future"
    if days_since_delivery > refund_days:
        return False, "refund window has expired"

    requested = money_value(amount)
    if requested is None or requested <= 0:
        return False, "invalid refund amount"
    paid = money_value(order.get("amount_paid"))
    if paid is None or paid < 0:
        return False, "invalid amount paid"
    if requested > paid:
        return False, "refund exceeds amount paid"
    manager_limit = money_value(policy.get("manager_limit"))
    if manager_limit is None or manager_limit < 0:
        return False, "invalid manager limit"
    if requested > manager_limit:
        return False, "refund exceeds manager limit"
    return True, "eligible for refund"
