# Fix config parsing, escapes, comments, and environment overrides

- Quoted values decode `\n`, `\t`, `\"`, and `\\`.
- Unquoted values strip an inline comment beginning with ` #`.
- A malformed line is recorded in `errors` and parsing continues.
- `APP_DB__HOST` maps to `db.host`; `APP_APP__DEBUG` maps to `app.debug` and is
  converted to bool. Unknown environment variables are ignored.
- Do not change the tests; do not add runtime dependencies.
