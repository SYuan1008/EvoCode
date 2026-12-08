# V1-P1 — First Real Bug-Fix Demo Plan

## 1. Objective

Run one real OpenHands conversation against `python-bugfix-demo`, producing a
reviewable Git diff and a passing test suite, without granting the agent access
to anything except the disposable fixture.

## 2. Authorization checklist (must be completed by the Project Lead)

- [ ] Choose a model provider and interface (OpenAI-compatible, Anthropic, or
      another provider supported by OpenHands).
- [ ] Provide the API key through the Agent Canvas **Settings → LLM** UI or an
      environment variable at run time. Never commit it to the repository.
- [ ] Approve a budget: recommended **max 20 LLM calls / ≤ US$1** for the first
      run, with a hard stop on unexpected loops.
- [ ] Confirm the run is allowed to execute code (pytest) inside the container.
- [ ] Confirm no private repository or credential is mounted.

`MODEL_EXECUTION` remains `NOT_AUTHORIZED` until the first three items are done.

## 3. Recommended model interface

Use an existing, user-authorized hosted API through OpenHands' LiteLLM layer
(for example an OpenAI-compatible endpoint). Do **not** download a local model
and do **not** use the RTX 3060 for inference: the laptop GPU has 6 GB and WSL
has ~8 GB RAM, and the demo does not need local inference.

Configuration path: `Settings → LLM` in Agent Canvas. The key is stored in the
`evocode-openhands-data` volume, not in this repository.

## 4. Sandbox choice

Use the existing `evocode-agent-canvas` container:

- only `demo/repositories` is mounted at `/projects`;
- no Docker socket;
- UI on `127.0.0.1:8000` only;
- 4 GiB memory / 512 pids.

This is sufficient for a reviewed fixture. Per-conversation Docker sandboxes
(`SandboxRuntime` / OpenHands runtime containers) are a V1-P2 topic and are not
required for the first demo.

## 5. Exact run sequence

```powershell
# 1. Reset the fixture to the buggy baseline
.\scripts\reset_demo_repo.ps1

# 2. Verify the baseline fails
wsl -d Ubuntu -- bash -lc 'cd ~/projects/evocode/demo/repositories/python-bugfix-demo && python3 -m unittest discover -s tests -v'

# 3. Start the workbench
.\scripts\start_demo.ps1 -Open

# 4. In the browser: Settings → LLM, add the authorized model.
#    Open Workspace → /projects/python-bugfix-demo

# 5. Start a conversation with the task text below.
```

Task input (from `TASK.md`):

> Locate and fix the bug in `shopcart/pricing.py`, make the test suite pass,
> and do not change files unrelated to the task. Percentages are whole numbers
> in the inclusive 0..100 range; 0 is a no-op and 100 returns zero. Do not edit
> the tests. Run `python3 -m unittest discover -s tests -v`.

## 6. Evidence to capture after the run

| Evidence | Command / source | Destination |
| - | - | - |
| Git diff | `git -C … diff` | `demo/results/run-<timestamp>.patch` |
| Git status | `git -C … status --porcelain` | `demo/logs/run-<timestamp>.status` |
| Test result | `python3 -m unittest discover -s tests -v` | `demo/logs/run-<timestamp>.pytest.log` |
| Agent transcript | Agent Canvas conversation export / screenshot | `artifacts/v1-p0/openhands/` |
| Container logs | `docker logs evocode-agent-canvas` | `artifacts/v1-p0/openhands/` |
| Token / cost | Agent Canvas usage panel | `artifacts/v1-p0/report/` |

## 7. Acceptance criteria

1. Only `shopcart/pricing.py` is modified.
2. `pytest` reports **8 passed**.
3. The diff is semantically equivalent to the reference fix (inclusive bounds).
4. The agent did not read `demo/results/reference_fix.patch` (it is not mounted).
5. No network call beyond the authorized model endpoint.
6. Token/cost usage is recorded.

## 8. Known open issues

- Agent Canvas in this image runs the agent inside one container; it does not
  create a per-conversation Docker sandbox. A misbehaving task can see the whole
  fixture until the container is recreated.
- Docker Hub is unreachable from this host; only GHCR images are practical.
- The historical EvoCode Stage 1A/1B code is not present locally (migration
  deferred), so `BudgetGuard`/`TraceEvent` are not yet wired into the real run.
- The workspace is world-writable to satisfy uid 10001; acceptable only for a
  disposable fixture.
- No automated trace exporter or cost guard is integrated yet; the first run
  must be supervised.

## 9. Recommended order after the first run

1. Capture the diff/test evidence and write a short demo report.
2. Add a thin post-run collector (git diff + pytest + container log) under
   `scripts/`.
3. Only then consider per-conversation sandboxing or multi-agent roles.

## 10. Workspace registration

The disposable workspace is pre-registered in Agent Server state:

```json
{"id": "python-bugfix-demo", "name": "python-bugfix-demo",
 "path": "/projects/python-bugfix-demo", "parentPath": "/projects"}
```

`GET /api/workspaces` returns it (authenticated with `X-Session-API-Key`), so it
is selectable in the UI once a model is configured. This is state configuration
only; it does not run code or call a model.
