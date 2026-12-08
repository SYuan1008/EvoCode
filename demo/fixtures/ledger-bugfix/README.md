# Ledger Bugfix Demo

V3-P2A Train task. Baseline bugs: balance overwrite, per-account idempotency,
and transfer fee not deducted from the destination. Run:

```bash
python3 -m unittest discover -s tests -v
```
