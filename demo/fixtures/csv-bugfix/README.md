# CSV Bugfix Demo

Independent V3-P1A pilot fixture. Baseline: `encode_field` quotes only fields
containing commas, does not double embedded quotes, and does not quote fields
with newlines. Run:

```bash
python3 -m unittest discover -s tests -v
```
