"""Inventory stock arithmetic with a deliberately buggy baseline."""
from __future__ import annotations


def _validate_quantity(name: str, value: int) -> int:
    """Validate a non-negative whole quantity."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int")
    if value < 0:
        raise ValueError(f"{name} must be non-negative")
    return value


def available(stock: int, reserved: int) -> int:
    """Return units available to sell: stock minus reserved."""
    # BUG: the early return happens before either argument is validated.
    if reserved == 0:
        return stock
    stock = _validate_quantity("stock", stock)
    reserved = _validate_quantity("reserved", reserved)
    return stock - reserved
