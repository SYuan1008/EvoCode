# Fix warehouse discount boundaries

`apply_discount(amount_cents, percent)` must accept whole percentages from 0
through 100 inclusive:

- 0% returns the original amount;
- 100% returns 0;
- values below 0 or above 100 raise `ValueError`;
- non-integer / bool percent raises `TypeError`;
- negative amount raises `ValueError`;
- discount rounds down to the nearest cent.

Do not modify tests. Do not add runtime dependencies. Only change what is
needed.
