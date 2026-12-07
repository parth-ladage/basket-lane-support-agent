"""Customer-facing replies built from fixed text and validated tracking fields."""
from __future__ import annotations

import re

from support.policy import store_date

FOLLOW_UP = "A person from our support team will follow up."
HANDOFF_UNAVAILABLE = "I couldn't connect you to our support team right now."
ORDER_UNAVAILABLE = "I couldn't find that order on your account."
REFUND_DECLINED = "Your refund wasn't approved, so no refund was issued."
REFUND_CONFIRMED = "Your refund has been issued."
REFUND_ALREADY_ISSUED = "That refund has already been issued."
REFUND_UNCONFIRMED = "I couldn't confirm that your refund was issued."
REFUND_PENDING_REVIEW = (
    "An earlier refund for this order is still unconfirmed. "
    "Please contact our support team before requesting another refund."
)

_STATUS_LABELS = {
    "placed": "placed",
    "shipped": "shipped",
    "out_for_delivery": "out for delivery",
    "delivered": "delivered",
    "cancelled": "cancelled",
}
_COURIER_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &'’.\-]{0,63}")


def tracking_reply(order_id: str, tracking: dict) -> str | None:
    """Format the status and usable optional details for the verified order."""
    status = tracking.get("status")
    if not isinstance(status, str) or status not in _STATUS_LABELS:
        return None

    parts = [f"Your order {order_id} is {_STATUS_LABELS[status]}."]
    courier = tracking.get("courier")
    if isinstance(courier, str) and _COURIER_NAME.fullmatch(courier):
        parts.append(f"The courier is {courier}.")
    if status == "delivered":
        delivered = store_date(tracking.get("delivered_date"))
        if delivered is not None:
            parts.append(f"It was delivered on {delivered.isoformat()}.")
    else:
        eta = store_date(tracking.get("eta"))
        if eta is not None:
            parts.append(f"Expected delivery is {eta.isoformat()}.")
    return " ".join(parts)
