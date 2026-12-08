# Parser Bugfix Demo

V3-P2A held-out test task. Baseline bugs: escapes are not decoded, unquoted
inline comments leak into values, and environment overrides are flat instead of
nested. Run:

```bash
python3 -m unittest discover -s tests -v
```
