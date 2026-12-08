# Warehouse Bugfix Demo

Small pure-Python fixture for the EvoCode multi-agent workflow.

Baseline: `apply_discount` rejects the legal 0%/100% boundaries and treats 0%
as a full discount. Run:

```bash
python3 -m unittest discover -s tests -v
```
