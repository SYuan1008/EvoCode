# EvoCode System Design (V4-P1)

## Product layers

```text
Layer 5  Product console (apps/evocode_console)
           five read-only modules + new-task entry plan
Layer 4  EvoCode orchestration / evidence
           roles, workflow, evaluation, SkillStore, trace adapters
Layer 3  Model gateway boundary (LiteLLM)
           virtual keys, provider routing, SpendLogs
Layer 2  Agent runtime (OpenHands Agent Server 1.66.0 + Docker)
           conversations, tools, event store
Layer 1  Upstream UI (OpenHands Agent Canvas)
           conversation rendering and live workbench
```

EvoCode does not own Layer 1/2/3. It owns the product/evidence layer and the
project-specific orchestration.

## Components and responsibilities

| Component | Responsibility | Owner |
|---|---|---|
| Agent Canvas | live UI, conversation/history rendering | OpenHands upstream |
| Agent Server | conversation API, events, Docker runtime | OpenHands upstream |
| LiteLLM | provider routing, virtual keys, budgets, SpendLogs | LiteLLM upstream |
| `evocode/p1a.py` | typed P1A client and key manager | EvoCode integration |
| `evocode/roles.py` | Coder/Reviewer/Tester prompts and tool policy | EvoCode |
| `evocode/workflow.py` | sequential workflow, review/rework, test verification | EvoCode |
| `evocode/evaluation/` | frozen tasks, Coder runner, skill conditions | EvoCode |
| `evocode/evolution/` | trace conversion, SkillStore, gate/store regressions | EvoCode |
| `apps/evocode_console/` | unified console, sanitized read-only API | EvoCode |
| `scripts/` | start/stop/check, experiment runners, acceptance | EvoCode |

## Runtime data flow

### Read-only history

```text
browser -> console server (127.0.0.1:8010)
       -> data.py reads artifacts/*.json and skills/coder/*
       -> HTTP GET to Canvas/Agent Server/LiteLLM for status only
       -> HTML/JS renders escaped values
```

No model request, no key creation, no host shell.

### New task (authorized real path)

```text
authorization file -> scripts/v2_p1_real.py
  -> Workflow -> P1ARoleAdapter -> P1AClient
  -> Agent Server -> per-conversation Docker container
  -> LiteLLM /v1 -> DeepSeek
  -> events/tests/diff -> artifacts
```

The console only returns the command plan and links to Canvas; it never executes
a host command from a browser request.

### Fake Upstream new-task verification

```text
scripts/v4_p1_fake_task.py
  -> P1AClient -> Docker P1A -> LiteLLM -> Fake Upstream
  -> fake-coder-good -> tests 8/8 -> result JSON
```

This exercises submit/tools/tests/result回传 without a paid provider call.

## Safety invariants

1. The console binds loopback only.
2. The console has no write endpoint and no shell endpoint.
3. Evidence API uses a whitelist; unknown ids return 404.
4. Static file resolution rejects traversal.
5. All artifact-derived text is HTML-escaped.
6. Provider/master keys never enter conversation state or browser JSON.
7. Paid runs require an explicit authorization file and short-lived key.
8. Fake Upstream/Mock results are tagged and never presented as capability.
9. Skill v1 is current; rejected v2 remains in `skills/coder/rejected/`.
10. Historical conversations and artifacts are not deleted.

## Failure model

| Failure | Handling |
|---|---|
| P1A 429 / timeout | typed exceptions; counted; no silent model switch |
| Reviewer invalid JSON | one format-repair turn, then fail closed; never default APPROVE |
| Test tamper | workflow detects changed test files; fail |
| Coder rework | at most one round; new Reviewer conversation for recheck |
| Budget/time | `BudgetExceeded` / authorization guard; stop |
| Console API error | JSON 404/500; no data mutation |
| Missing service | page still loads historical mode; status shows down |

## Design decisions

- Reuse Canvas instead of forking it.
- Build a small Python stdlib console instead of a new React app.
- Keep real execution in CLI runners; no web shell.
- Store evidence as JSON and derive every UI metric from it.
- Separate **HardSuccess** (tests) from **CompleteSuccess** (normal finish).
- Separate **mechanism PASS** from **capability improvement**.
- Retain the rejected V3-P2C candidate for audit; never promote it.

## Residual risks

Rootful Docker, writable rootfs, open egress, and LiteLLM soft budget remain.
The product is a local demo, not a malicious-code sandbox.
