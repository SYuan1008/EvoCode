# Fix invoice discount/tax order and refunds

- Apply the percentage discount before tax.
- Round each percentage calculation half up to the nearest cent.
- A refund for `n` units returns the actual paid amount for those units,
  including the proportional discount and tax, rounded per unit.
- Invalid quantities, amounts, and basis points raise `ValueError`/`TypeError`.
- Do not change the tests; do not add runtime dependencies.
