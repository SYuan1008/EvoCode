"""Order state machine and tax rounding with a deliberately buggy baseline."""
from __future__ import annotations

VALID_STATES = ("pending", "paid", "shipped", "cancelled")


def transition(current: str, event: str) -> str:
    """Return the next order state, or raise ValueError for an illegal move."""
    if current not in VALID_STATES:
        raise ValueError(f"unknown state: {current}")
    if event == "pay":
        # BUG: any state can be paid again, including cancelled/shipped.
        return "paid"
    if event == "ship":
        if current == "paid":
            return "shipped"
        raise ValueError("only a paid order can ship")
    if event == "cancel":
        if current in ("pending", "paid"):
            return "cancelled"
        raise ValueError("only a pending or paid order can be cancelled")
    raise ValueError(f"unknown event: {event}")


def total_cents(subtotal_cents: int, tax_bps: int) -> int:
    """Return subtotal plus tax in basis points, rounded half up."""
    if isinstance(subtotal_cents, bool) or not isinstance(subtotal_cents, int):
        raise TypeError("subtotal_cents must be an int")
    if subtotal_cents < 0:
        raise ValueError("subtotal_cents must be non-negative")
    if isinstance(tax_bps, bool) or not isinstance(tax_bps, int):
        raise TypeError("tax_bps must be an int")
    if tax_bps < 0:
        raise ValueError("tax_bps must be non-negative")
    # BUG: truncates the tax fraction instead of rounding half up.
    return subtotal_cents + (subtotal_cents * tax_bps) // 10000
