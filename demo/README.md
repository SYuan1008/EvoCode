# Demo workspace

- `repositories/python-bugfix-demo` — the only directory mounted into the
  Agent Canvas container (at `/projects`). It is a disposable fixture with an
  intentional percentage-discount validation bug.
- `results/` — baseline commit id and the reference fix patch. **Do not mount
  this directory into the agent container.**
- `logs/` — pytest and run logs.

Reset the fixture before every agent run:

```bash
git -C repositories/python-bugfix-demo reset --hard v0-bug
git -C repositories/python-bugfix-demo clean -fd
```
