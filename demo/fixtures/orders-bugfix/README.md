# Orders Bugfix Demo

Held-out V3-P0 fixture. Baseline bugs: `transition` lets cancelled/shipped
orders be paid again, and `total_cents` truncates tax instead of rounding half
up. Run:

```bash
python3 -m unittest discover -s tests -v
```
