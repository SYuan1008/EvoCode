# EvoCode

**A traceable, self-evolving coding-agent product built on OpenHands and LiteLLM.**

EvoCode turns the OpenHands coding agent into a reproducible product workflow:
a single agent, a Coder → Reviewer → Tester team, and a real SkillOpt self-evolution
loop — with frozen tests, real cost accounting, and an honest gate.

> **Status:** local portfolio release `evocode-v1.0.0`.
> The product is a **read-only historical demo** by default; paid runs require a
> fresh signed authorization. No model is called when you open the console.

![Overview](docs/screenshots/overview.png)

## Highlights

- **Real single-agent coding** — V1 fixed a real fixture, 8/8 tests, 11 calls,
  US$0.0042934.
- **Real multi-agent workflow** — Coder / Reviewer / Tester in independent
  OpenHands conversations; 21 calls, APPROVE, 8/8 tests.
- **Real self-evolution** — one real SkillOpt reflection generated Candidate v2;
  four real Scheduler runs; the frozen Gate rejected it
  (`REJECT_NO_STRICT_IMPROVEMENT`).
- **Traceable evidence** — 113 real calls / 904,430 tokens / US$0.05086502 in
  the console scope, reconciled from original JSON.
- **Safe product console** — five modules, read-only JSON APIs, loopback only,
  no Web shell, no provider key in the browser.
- **No-key history demo** — the console runs without any provider/master key.

## Architecture

```mermaid
flowchart LR
  B[Browser<br/>127.0.0.1:8010] --> C[EvoCode Console]
  C -->|read-only JSON| E[(Artifacts / SkillStore)]
  C -->|HTTP status| H[OpenHands Agent Server]
  C -->|link| U[Official Agent Canvas]
  H --> D[Per-conversation Docker runtime]
  D --> G[LiteLLM Gateway]
  G --> P[DeepSeek API]
  C -->|run plan only| CLI[Authorized CLI / Canvas]
```

**Upstream:** OpenHands provides the agent loop, tool calling, Canvas and Docker
Conversation Runtime. LiteLLM provides the OpenAI-compatible gateway, virtual
keys and SpendLogs. SkillOpt-Sleep provides reflection, `EditRecord`, gate and
staging primitives.

**EvoCode adds:** the P1A integration, Coder/Reviewer/Tester orchestration,
frozen evaluation fixtures, trace adapters, SkillStore, real evidence pipeline,
V3-P2C experiment, and the V4 unified console.

## Product screens

### Coding Agent

![Coding Agent](docs/screenshots/coding.png)

### Multi-Agent Workflow

![Multi-Agent](docs/screenshots/workflows.png)

### Self-Evolution

![Self-Evolution](docs/screenshots/evolution.png)

### Evaluation

![Evaluation](docs/screenshots/evaluation.png)

## Quick start — no API key

### WSL / Linux

```bash
git clone <this-repository> evocode
cd evocode
bash scripts/start_evocode.sh
bash scripts/check_evocode.sh
```

Open **http://127.0.0.1:8010/**.

The console binds loopback only. It needs Python 3.12 (stdlib) and `curl`; it does
**not** read provider/master keys and does not create a virtual key. The official
Canvas/P1A/LiteLLM services are optional for history replay; status cards show
unavailable if they are not running.

### Windows PowerShell

```powershell
wsl -d Ubuntu -- bash -lc "cd /path/to/evocode && bash scripts/start_evocode.sh"
wsl -d Ubuntu -- bash -lc "cd /path/to/evocode && bash scripts/check_evocode.sh"
```

Stop only the console:

```bash
bash scripts/stop_evocode.sh
```

## Real task execution

Real runs are deliberately **not** triggered by opening the console.

### Single agent — official Canvas

Start the existing OpenHands stack and open
`http://127.0.0.1:8000/canvas`. The Canvas backend is
`http://127.0.0.1:8001`.

### Multi-agent — CLI

```bash
python3 scripts/authorize_run.py \
  --operator "your-name" \
  --scope "V2-P1 single real multi-agent run" \
  --task warehouse-bugfix \
  --model evocode-deepseek \
  --max-calls 30 --max-cost-usd 1.0 --max-seconds 1800 \
  --out artifacts/authorization.json

python3 scripts/v2_p1_real.py --authorization-file artifacts/authorization.json
```

`authorize_run.py` requires a local HMAC key (see
[docs/authorization.md](docs/authorization.md)). `authorized: true` alone is
not enough; authorizations are signed, expiring, task/model/budget-bound and
one-shot. A consumed or expired file is rejected.

### Fake Upstream new-task path (zero paid calls)

```bash
python3 scripts/v4_p1_fake_task.py
```

This uses the real P1A/Docker path with the local Fake Upstream model. It
validates submit → tools → tests → result回传 without a provider charge.

## Self-evolution result

The real V3-P2C chain:

1. two real Ledger completion failures;
2. one real SkillOpt reflection;
3. two model-generated `EditRecord`s → Candidate v2;
4. four real Scheduler runs (`v1, v2, v2, v1`);
5. frozen Gate → **REJECT_NO_STRICT_IMPROVEMENT**.

| Arm | Calls | Tokens | Cost (US$) |
|---|---:|---:|---:|
| v1 | 13 | 117,381 | 0.00735429 |
| v2 | 10 | 83,862 | 0.00506532 |
| observed change | -23.1% | -28.6% | -31.1% |

Both arms: **2/2 HardSuccess, 2/2 CompleteSuccess**. One task, two runs per arm;
the efficiency change is a secondary observation, **not a proven generalization**.
Candidate v2 is stored rejected; **v1 is current**.

## Evaluation summary

| Experiment | Task | Hard | Complete | Calls | Cost (US$) |
|---|---|---|---:|---:|---:|
| V1 | percent-discount | 8/8 tests | yes | 11 | 0.0042934 |
| V2-P1 | warehouse-discount | APPROVE; 8/8 | yes | 21 | 0.0092683 |
| V3-P1B | cache + csv | 2/2 each | 6/6 | 33 | 0.01123463 |
| V3-P2B | ledger-bugfix | 2/2 code | 0/2 | 24 | 0.01315827 |
| V3-P2C | scheduler-bugfix | 2/2 each | 2/2 each | 24 | 0.01291042 |
| **Total** | | | | **113** | **0.05086502** |

Full details: [docs/evaluation_summary.md](docs/evaluation_summary.md),
[docs/results/v4-p1-product.md](docs/results/v4-p1-product.md).

Do not compare V1 and V2 across different tasks as a multi-agent benefit.

## Current limitations

- The console is read-only for new work; execution is Canvas/CLI, not a Web scheduler.
- V3-P2B normal completion remains 0/2 (max iterations after passing tests).
- V3-P2C candidate was rejected; no capability gain is claimed.
- Parser/Billing held-out tasks remain unused.
- Small samples (2–4 runs) do not support statistical generalization.
- Docker remains rootful with writable rootfs/open egress.
- LiteLLM `max_budget` is a soft target, not a provider hard cap.
- Chrome headless CLI is used for acceptance; Playwright is not required.

## Security

- Console binds `127.0.0.1:8010`; no public bind.
- No write API, no arbitrary host-shell endpoint.
- Unknown API/evidence and static traversal return 404.
- Provider/master keys never enter conversation state or browser JSON.
- Signed, expiring, one-shot authorization with atomic local consumption; see
  [docs/authorization.md](docs/authorization.md).
- Historical `authorization.json` files are excluded from this release.
- Do not run untrusted code; this is a demo, not a malicious-code sandbox.

## Repository layout

```text
apps/evocode_console/   product console + sanitized APIs
evocode/                P1A client, roles, workflow, evaluation, SkillStore, auth
scripts/                start/stop/check, auth, real runners, Fake Upstream
config/                 safe example configuration (no .env, no keys)
tests/                   offline authorization/security tests
demo/fixtures/           deterministic coding fixtures
skills/coder/            v1 current; v2 rejected; history
docs/                    architecture, implementation map, results, screenshots
```

## Documentation

- [System design](docs/system_design.md)
- [Implementation map](docs/implementation_map.md)
- [Technical architecture](docs/technical_architecture.md)
- [Evaluation summary](docs/evaluation_summary.md)
- [Final acceptance](docs/final_acceptance.md)
- [Reproduction guide](docs/reproduction_guide.md)
- [Authorization](docs/authorization.md)
- [Interview demo](docs/interview_demo.md)
- [Upstream vs EvoCode](docs/upstream_vs_evocode.md)
- [Sanitized experiment reports](docs/results/)

## License

EvoCode original code is released under the MIT License (see `LICENSE`); the
owner may choose Apache-2.0 instead. Upstream projects retain their own licenses;
see `NOTICE`. No upstream source is vendored here.

## Acknowledgments

OpenHands (agent loop, Canvas, Docker runtime), LiteLLM (gateway/virtual keys),
SkillOpt-Sleep (reflection/gate primitives), PostgreSQL, and the Python
community. EvoCode is an integration and evidence product, not a replacement
for those projects.
