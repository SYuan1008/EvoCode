# Fix interval merging and availability cache

`merge_intervals` must merge overlapping and adjacent intervals. `available_slots`
must return only free slots at least `min_minutes` long. `Planner.add` must
invalidate cached availability.

- Adjacent means `next.start == previous.end`.
- `Interval` rejects negative starts and `end <= start`.
- `min_minutes` must be positive.
- Do not change the tests; do not add runtime dependencies.
