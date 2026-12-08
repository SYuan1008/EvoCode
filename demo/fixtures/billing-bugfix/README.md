# Billing Bugfix Demo

V3-P2A held-out test task. Baseline bugs: tax is applied before the discount,
and refunds ignore discount/tax. Run:

```bash
python3 -m unittest discover -s tests -v
```
