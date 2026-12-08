# Fix order state and tax rounding

`transition(current, event)` must enforce the state machine:

- `pending --pay--> paid`; `paid --ship--> shipped`;
- `pending|paid --cancel--> cancelled`;
- every other move raises `ValueError`.

`total_cents(subtotal_cents, tax_bps)` must add tax in basis points and round
half up; reject bool/float and negative values. Do not change tests; do not add
dependencies.
