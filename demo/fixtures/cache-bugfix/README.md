# Cache Bugfix Demo

Independent V3-P1A pilot fixture. Baseline: `Cache` uses a mutable class-level
`entries` dict, so all instances share state. Run:

```bash
python3 -m unittest discover -s tests -v
```
