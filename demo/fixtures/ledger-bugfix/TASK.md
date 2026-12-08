# Fix ledger state, idempotency, and transfer fees

`Ledger` must keep a running balance per account and apply each operation once.

- `post` accumulates the amount into the account balance.
- Idempotency keys are global across accounts; a duplicate key is a no-op.
- `transfer` debits the source by the full amount, credits the destination
  `amount - fee`, and credits `fees` with the fee.
- `fee_bps` must be in the inclusive range 0..10000; invalid values raise
  `ValueError`.
- Do not change the tests; do not add runtime dependencies.
