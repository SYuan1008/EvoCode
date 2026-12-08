# EvoCode Project Architecture

## Purpose

EvoCode is a local, reproducible demonstration of a real coding agent. It is an
integration and operations layer around upstream OpenHands and LiteLLM, plus a
disposable demo repository and evidence pipeline. It is not a new agent
framework.

## Runtime topology

```
Browser
  │  http://127.0.0.1:8000/canvas
  ▼
OpenHands Agent Canvas 1.48.0 (Docker container, host loopback only)
  │  backend selected in the browser: http://127.0.0.1:8001
  ▼
P1A Agent Server 1.66.0 (host WSL2, uid 1001)
  │  OH_CONVERSATION_RUNTIME=docker
  ▼
per-conversation agent-server container (Docker bridge, uid 1001)
  │  tools: terminal, file_editor; workspace /workspace
  │  LLM base_url: http://host.docker.internal:4001/v1
  ▼
nginx path filter — 172.17.0.1:4001, only /v1 and /health
  ▼
LiteLLM Proxy 1.112.1 — admin 127.0.0.1:4000, DB-backed virtual keys
  ├── PostgreSQL 16.15 — 127.0.0.1:55432, keys/spend
  └── DeepSeek API — https://api.deepseek.com, model deepseek-flash
```

The fake OpenAI-compatible upstream at `127.0.0.1:18080` is test-only. It is not
a model and is never presented as a real coding result.

## Components

| Component | Owner | Role |
| - | - | - |
| Agent Canvas | OpenHands upstream | browser UI, conversation/event rendering, backend registry |
| Agent Server | OpenHands upstream | conversation API, event store, Docker runtime orchestration |
| per-conversation container | OpenHands runtime + Docker | isolated execution workspace and tools |
| LiteLLM Proxy | LiteLLM upstream | OpenAI-compatible gateway, virtual keys, budgets, rate limits |
| PostgreSQL | LiteLLM dependency | virtual-key and spend store |
| nginx path filter | EvoCode integration | expose only `/v1`/`/health` to the Docker bridge |
| start/stop/check/reset scripts | EvoCode | lifecycle, health, safe fixture reset |
| demo fixture | EvoCode | `python-bugfix-demo` at `v0-bug` |
| evidence pipeline | EvoCode | trace, diff, tests, usage, security, redaction |

## Data and control flows

### Start

`scripts/start_demo.sh` starts the Canvas container, P1A Agent Server, and the
gateway (PostgreSQL, LiteLLM, nginx, fake upstream). It checks health and
`conversation_runtime=docker`. It never calls a model.

### Conversation creation

1. Canvas (or the P1A API) sends `POST /api/conversations` to 8001.
2. P1A creates a per-conversation container, mounts the one-time workspace, and
   forwards the conversation to the inner Agent Server.
3. The inner Agent Server receives the LLM config and tools. It stores the
   virtual key; it never receives the DeepSeek provider key.

### Model call

1. The agent chooses `terminal` / `file_editor` and asks the LLM for the next
   step.
2. The inner Agent Server calls the OpenAI-compatible endpoint at
   `host.docker.internal:4001/v1` with the virtual key.
3. nginx forwards only `/v1` to LiteLLM; admin paths return 404.
4. LiteLLM validates the virtual key, model allowlist, budget, RPM, parallel
   limit, and expiry; it routes `deepseek/deepseek-flash` to DeepSeek with the
   provider key from its own environment.
5. LiteLLM records usage/spend in PostgreSQL.

### Tools and evidence

- Tools run inside the conversation container: terminal commands, file edits,
  tests.
- Events are stored by the Agent Server and can be read through
  `/api/conversations/{id}/events/search`.
- Evidence files: `agent_trace.json`, `git_diff.patch`, `tests_before.log`,
  `tests_after.log`, `final_response.json`, `model_usage.json`,
  `security_check.json`, `revoke_final.json`, `cleanup.json`.

### Stop

`scripts/stop_demo.sh` stops conversation containers, P1A, the gateway, and the
Canvas. It preserves the Canvas volume, PostgreSQL data, keys, and Git
checkpoints. Destructive removal is opt-in.

## Trust boundaries

- Browser ↔ Canvas: loopback only.
- Canvas ↔ P1A: loopback, session API key.
- Conversation container ↔ gateway: Docker bridge to nginx `/v1` only.
- LiteLLM admin: loopback only; not reachable through nginx.
- DeepSeek provider key: LiteLLM environment only.
- Conversation: short-lived, model-scoped virtual key only.
- Execution container: no Docker socket, non-root, cap-drop ALL,
  no-new-privileges, resource limits.

Residual risks: rootful Docker, writable container rootfs, open egress, and a
non-strict LiteLLM budget. These are documented, not hidden.

## Ports and files

| Item | Value |
| - | - |
| Canvas | `127.0.0.1:8000/canvas` |
| P1A Agent Server | `127.0.0.1:8001` |
| LiteLLM admin | `127.0.0.1:4000` |
| nginx conversation path | `172.17.0.1:4001/v1` |
| PostgreSQL | `127.0.0.1:55432` |
| Fake upstream | `127.0.0.1:18080` |
| Canvas container | `evocode-agent-canvas` |
| Canvas volume | `evocode-openhands-data` |
| P1A state | `.runtime/p1a-state` |
| Gateway state | `.runtime/r1` |
| Real-run evidence | `artifacts/v1-p1b-deepseek` |
| P1C evidence | `artifacts/v1-p1c` |

## What is not here

No custom agent algorithm, no new frontend, no custom sandbox, no multi-agent
scheduler, no memory system, no self-evolution, and no strict financial hard
cap. Those are future work and must not be attributed to EvoCode today.


## V1-P1C-R1 live web additions

The live Canvas run used the official isolated-workspace mode:

- Canvas `POST /api/conversations` creates the conversation with
  `workspace.working_dir=/workspace` and an isolated workspace; host folders
  are not attachable in this backend mode.
- A read-only fixture HTTP server on `172.17.0.1:19000` serves the bare
  `python-bugfix-demo.git`; the agent clones it into `/workspace` inside the
  Docker conversation. The golden fixture is never mounted.
- The UI does not expose `autotitle`; the browser create request was given the
  official `autotitle:false` field to avoid title-generation competing with the
  first agent call under `max_parallel_requests=1`.
- `rpm_limit=2` caused controlled 429s; the UI was used to resume after reset.
- Conversation events are persisted independently of the execution container:
  after `DELETE .../runtime` (204), `GET conversation` is 200 and all 33 events
  remain. The UI still shows the task/tools/final answer; the runtime reports
  `missing`, `can_resume:true`. Opening the conversation can auto-resume a new
  runtime container without a model call.
- The live conversation `6d62b508-9778-4bfb-a83e-3e4d047f6c98` is preserved.

## V3/V4 update (current)

The V1/V2 architecture above remains the runtime base. V3 added:

- frozen V3 evaluation tasks and real A/B/C/Candidate runs;
- a pinned SkillOpt-Sleep backend and real self-evolution experiment;
- SkillStore v1 current / rejected v2;
- V4 unified console at `127.0.0.1:8010` with Overview, Coding Agent,
  Multi-Agent, Self-Evolution and Evaluation.

V3-P2C made one real reflection and four real Scheduler validation runs; the
candidate was rejected (`REJECT_NO_STRICT_IMPROVEMENT`). The older statement
that self-evolution is "not implemented" is superseded: the mechanism is
implemented and demonstrated, while a general capability improvement is not
proven. See `docs/technical_architecture.md` and `docs/evaluation_summary.md`.

