"""Invoice calculation with a deliberately buggy operation order."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LineItem:
    sku: str
    quantity: int
    unit_cents: int


def _validate_bps(bps: int) -> None:
    if isinstance(bps, bool) or not isinstance(bps, int):
        raise TypeError("basis points must be an int")
    if bps < 0 or bps > 10000:
        raise ValueError("basis points must be between 0 and 10000")


def _pct(amount: int, bps: int) -> int:
    _validate_bps(bps)
    return (amount * bps + 5000) // 10000


def discount(amount_cents: int, bps: int) -> int:
    return amount_cents - _pct(amount_cents, bps)


def tax(amount_cents: int, bps: int) -> int:
    return amount_cents + _pct(amount_cents, bps)


def subtotal(lines: list[LineItem]) -> int:
    total = 0
    for item in lines:
        if not isinstance(item.quantity, int) or isinstance(item.quantity, bool):
            raise TypeError("quantity must be an int")
        if item.quantity < 0:
            raise ValueError("quantity must be non-negative")
        if not isinstance(item.unit_cents, int) or isinstance(item.unit_cents, bool):
            raise TypeError("unit_cents must be an int")
        if item.unit_cents < 0:
            raise ValueError("unit_cents must be non-negative")
        total += item.quantity * item.unit_cents
    return total


def total(lines: list[LineItem], discount_bps: int = 0, tax_bps: int = 0) -> int:
    sub = subtotal(lines)
    # BUG: tax is applied before the discount.
    taxed = tax(sub, tax_bps)
    return discount(taxed, discount_bps)


def refund(lines: list[LineItem], quantities: dict[str, int],
           discount_bps: int = 0, tax_bps: int = 0) -> int:
    # BUG: refunds pay the full unit price and ignore discount/tax.
    return sum(item.unit_cents * quantities.get(item.sku, 0) for item in lines)
