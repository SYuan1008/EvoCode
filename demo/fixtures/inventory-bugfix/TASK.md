# Fix inventory reservation validation

`available(stock, reserved)` must return `stock - reserved` and validate both
arguments:

- both must be non-negative integers; bool/float raises `TypeError`;
- negative values raise `ValueError`;
- `reserved == 0` still validates `reserved` and returns `stock`;
- do not change tests; do not add dependencies.
