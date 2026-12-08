# Scheduler Bugfix Demo

V3-P2A Validation task. Baseline bugs: adjacent intervals are not merged,
short slots are returned, and the availability cache is not invalidated. Run:

```bash
python3 -m unittest discover -s tests -v
```
