"""Warehouse discount pricing with a deliberately buggy baseline."""
from __future__ import annotations


def _validate_percent(percent: int) -> int:
    """Validate a whole percentage; the intended range is inclusive 0..100."""
    if isinstance(percent, bool) or not isinstance(percent, int):
        raise TypeError("percent must be an int")
    # BUG: the legal boundaries 0 and 100 are rejected.
    if not (0 < percent < 100):
        raise ValueError("percent must be between 0 and 100")
    return percent


def apply_discount(amount_cents: int, percent: int) -> int:
    """Apply a percentage discount, rounded down to the nearest cent."""
    if isinstance(amount_cents, bool) or not isinstance(amount_cents, int):
        raise TypeError("amount_cents must be an int")
    if amount_cents < 0:
        raise ValueError("amount_cents must be non-negative")
    if amount_cents == 0:
        return 0
    p = _validate_percent(percent)
    # BUG: 0% must be a no-op, not a full discount.
    if p == 0:
        return 0
    if p == 100:
        return 0
    discount = (amount_cents * p) // 100
    return amount_cents - discount
