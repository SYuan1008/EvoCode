"""Double-entry-style ledger with a deliberately buggy baseline."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    account: str
    amount_cents: int
    currency: str = "USD"
    idempotency_key: str = ""


class Ledger:
    def __init__(self) -> None:
        self.balances: dict[str, int] = {}
        self.seen: set[tuple[str, str]] = set()
        self.entries: list[Entry] = []

    def post(self, entry: Entry) -> int:
        if not isinstance(entry.account, str) or not entry.account.strip():
            raise ValueError("account must be non-empty")
        if isinstance(entry.amount_cents, bool) or not isinstance(entry.amount_cents, int):
            raise TypeError("amount_cents must be an int")
        if entry.currency != "USD":
            raise ValueError("only USD is supported")
        if entry.idempotency_key:
            # BUG: idempotency keys are scoped per account instead of globally.
            marker = (entry.account, entry.idempotency_key)
            if marker in self.seen:
                return self.balance(entry.account)
            self.seen.add(marker)
        self.entries.append(entry)
        # BUG: a new entry overwrites the running balance instead of accumulating.
        self.balances[entry.account] = entry.amount_cents
        return self.balance(entry.account)

    def transfer(self, source: str, destination: str, amount_cents: int,
                 fee_bps: int = 0, idempotency_key: str = "") -> None:
        if amount_cents <= 0:
            raise ValueError("amount_cents must be positive")
        # BUG: fee_bps is not validated.
        fee = (amount_cents * fee_bps) // 10000
        self.post(Entry(source, -amount_cents, idempotency_key=idempotency_key))
        # BUG: the destination is credited the full amount, not amount minus fee.
        self.post(Entry(destination, amount_cents, idempotency_key=idempotency_key))
        if fee:
            self.post(Entry("fees", fee, idempotency_key=idempotency_key))

    def balance(self, account: str) -> int:
        return self.balances.get(account, 0)

    def applied_entries(self) -> list[Entry]:
        return list(self.entries)
