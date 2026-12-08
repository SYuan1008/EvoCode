# Fix cache instance isolation

`Cache` must keep independent entries per instance.

- `put` stores a value; `get` returns it or the supplied default.
- Two `Cache` instances must not share entries.
- `clear` must clear only that instance.
- Do not change tests; do not add runtime dependencies.
