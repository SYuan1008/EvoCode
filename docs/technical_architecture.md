# EvoCode Technical Architecture (V4-P0)

## Product boundary

EvoCode is an integration product around OpenHands, LiteLLM and SkillOpt-Sleep.
It does not reimplement the agent loop, the Canvas frontend, or the SkillOpt
optimizer. The V4 console is a thin, read-only presentation layer over the
project's own artifacts and the existing local services.

```text
Browser 127.0.0.1:8010
  │
  ▼
EvoCode Console (apps/evocode_console)
  ├── static UI: five modules
  ├── /api/overview|coding|workflows|evolution|evaluation
  ├── /api/run/plan (no execution)
  ├── /api/evidence/<id>  (sanitized evidence only)
  └── /health             (reports model_calls = 0)
  │
  ├── HTTP status ──► Agent Canvas 127.0.0.1:8000
  ├── HTTP status ──► Agent Server 127.0.0.1:8001
  ├── HTTP status ──► LiteLLM 127.0.0.1:4000 / nginx 4001
  └── read JSON ────► artifacts/v1-* … artifacts/v3-p2c
```

## Why a console instead of a Canvas fork

- **Use first:** the official OpenHands Agent Canvas remains the coding UI and
  conversation viewer.
- **Integrate second:** EvoCode links to the Canvas and exposes its own
  evidence pages; it does not modify the Canvas image.
- **Build last:** a minimal Python stdlib console supplies the project-specific
  Overview / Self-Evolution / Evaluation views that Canvas does not have.

There is no custom React app, no copied Canvas source, and no new agent runtime.

## Modules

### Overview

Reads the artifact indexes and performs HTTP-only status checks. It shows:

- architecture and service health;
- current SkillStore pointer (v1);
- real vs Fake Upstream accounting;
- historical experiment status.

No endpoint calls a model. `check_evocode.sh` reports `model_calls=0`.

### Coding Agent

Replays the real V1-P1C-R1 conversation:

- conversation `6d62b508-9778-4bfb-a83e-3e4d047f6c98`;
- 33 events, terminal/file-editor calls, final response, diff, 8/8 tests,
  11 calls / 61,828 tokens / US$0.0042934;
- link to the official Canvas.

The "new run" control is disabled in the demo. A paid run requires a new
authorization and key.

### Multi-Agent Workflow

Replays V2-P1 from `artifacts/v2-p1/`:

- three independent role Conversations;
- Coder diff, Reviewer APPROVE, Tester independent 8/8 verification;
- 21 calls / 155,257 tokens / US$0.0092683.

The V2-P0 `REQUEST_CHANGES → rework → APPROVE` case is rendered with a **MOCK**
label and a Fake Upstream note. It is not presented as the real V2-P1 run.

### Self-Evolution

Replays V3-P2C from original JSON:

- T-A/T-B Ledger action counts, first test pass, max-iteration terminal event;
- one real Optimizer call and raw DeepSeek response;
- two applied `EditRecord`s and Candidate v2;
- four real Scheduler validation runs;
- Gate input and `REJECT_NO_STRICT_IMPROVEMENT`;
- current v1 and rejected v2;
- V3-P0 mock accept/rollback labeled **MOCK**.

### Evaluation

Merges the original per-run JSON into one table. Each row has an evidence
button. The UI does not compute alternative scores or compare different tasks.
Real and Mock rows are separated by the visible tag and filter.

## Data sources

| Domain | Source |
|---|---|
| V1 | `artifacts/v1-p1c-r1/*.json`, `agent_trace.json`, diff/tests |
| V2-P1 | `artifacts/v2-p1/workflow_trace.json`, review/test/usage |
| V2-P0 rework | `artifacts/v2-p0/integration_rework/` (MOCK) |
| V3-P1B | `artifacts/v3-p1b/experiment_matrix.json`, `cost_summary.json` |
| V3-P2B | `artifacts/v3-p2b/training_results.json`, `run_manifest.json` |
| V3-P2C | `artifacts/v3-p2c/trace_analysis.json`, `optimizer_trace.json`, `validation_results.json`, `gate_decision.json` |
| Skill | `skills/coder/current.json`, `baseline.md`, `rejected/v2.md`, `history.json` |

The console never exposes `model_usage.json` request rows (which historically
contain key hashes). It serves only aggregate totals and sanitized evidence.

## API surface

| Route | Purpose |
|---|---|
| `GET /health` | console health; `model_calls: 0` |
| `GET /api/all` | all five module payloads |
| `GET /api/overview` | status/architecture/cost |
| `GET /api/coding` | V1 replay |
| `GET /api/workflows` | V2-P1 + V2-P0 MOCK |
| `GET /api/evolution` | V3-P2C chain |
| `GET /api/evaluation` | per-run table |
| `GET /api/evidence/<id>` | whitelisted sanitized evidence |

No write endpoint, no shell endpoint, no arbitrary file read.

## Security

- bind `127.0.0.1:8010`;
- `X-Frame-Options: SAMEORIGIN`, `nosniff`, `no-referrer`, `no-store`;
- sanitize strings for `sk-…`, `DEEPSEEK_API_KEY=…`, `LITELLM_MASTER_KEY=…`;
- never return provider/master/virtual keys;
- status checks are GETs only;
- no Docker permission change, no socket mount, no host shell endpoint;
- stopping the console deletes no artifacts.

## Runtime lifecycle

`start_evocode.sh` starts only the console and waits for `/health`.
`check_evocode.sh` verifies five pages, API, Canvas, Agent Server, gateway and
Docker runtime via P1A. `stop_evocode.sh` stops only the console and leaves
history and the OpenHands stack intact. Root `start_demo.sh`/`stop_demo.sh`
remain responsible for the official services.

## Honest limits

- The console is read-only; it is not a job scheduler.
- Real runs are deliberately gated behind authorization and existing scripts.
- V3-P2C candidate was rejected; the UI shows no adopted v2.
- LiteLLM `max_budget` is soft, not a hard financial cap.
- Docker rootful / writable rootfs / open egress remain.
