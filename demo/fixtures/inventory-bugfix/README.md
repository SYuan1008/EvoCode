# Inventory Bugfix Demo

Held-out V3-P0 fixture. Baseline: `available` returns early for `reserved == 0`
and therefore never validates `reserved`, and bool/float reservations are
accepted. Run:

```bash
python3 -m unittest discover -s tests -v
```
