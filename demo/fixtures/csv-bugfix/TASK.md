# Fix CSV field quoting

`encode_field` must produce a valid CSV field.

- Quote a field when it contains a comma, double quote, CR, or LF.
- Inside a quoted field, double every embedded double quote.
- `write_row` joins encoded fields with commas and adds no newline.
- Do not change tests; do not add runtime dependencies.
