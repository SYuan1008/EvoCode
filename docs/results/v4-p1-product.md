# EvoCode V4-P1 Final Product Release Report

**Product URL:** `http://127.0.0.1:8010/`  
**Branch:** `v4-p1`  
**Tag:** `v4-p1`  
**Release tag:** `evocode-v1.0.0`  
**Status:** **PASS**  
**REAL_LLM_CALLS:** **0**

## 1. PASS / PARTIAL / FAIL

**PASS** for final product acceptance.

The five modules, historical evidence, new-task entry, Fake Upstream result path,
metrics reconciliation, security checks, no-key replay, start/stop/check, and
browser acceptance all pass. No paid model call was made.

This is a product-delivery PASS, not a claim that skill evolution proved a
general capability gain.

## 2. Final Commit / Tag

- Branch `v4-p1`
- Final tag `v4-p1` (the tag target is the final commit)
- Portfolio release tag `evocode-v1.0.0`
- Base `v4-p0` / `bd26cc3`
- All V1/V2/V3/V4 tags and artifacts preserved.

## 3. Product Running Address

- Console: **http://127.0.0.1:8010/**
- Overview: `http://127.0.0.1:8010/overview`
- Coding Agent: `http://127.0.0.1:8010/coding`
- Multi-Agent: `http://127.0.0.1:8010/workflows`
- Self-Evolution: `http://127.0.0.1:8010/evolution`
- Evaluation: `http://127.0.0.1:8010/evaluation`
- Official Canvas: `http://127.0.0.1:8000/canvas`
- Agent Server: `http://127.0.0.1:8001`

## 4. Five Module Acceptance

| Module | Result | Evidence shown |
|---|---|---|
| Overview | PASS | architecture, live status, current v1, 113 real calls, real/fake spend |
| Coding Agent | PASS | V1 `6d62b508…`, 33 events, diff, 8/8, 11 calls |
| Multi-Agent | PASS | V2-P1 three real roles, APPROVE, 8/8; V2-P0 MOCK rework |
| Self-Evolution | PASS | T-A/T-B traces, real reflection, Candidate v2, 4 validations, Gate reject |
| Evaluation | PASS | 16 rows, real/mock filter, evidence drawer, no cross-task claim |

## 5. New Task Execution Entry

The console now exposes a **New task entry** card on Coding Agent:

- **Single Agent — official Canvas**: links to `http://127.0.0.1:8000/canvas`.
- **Multi-Agent — authorized CLI**:
  `python3 scripts/v2_p1_real.py --authorization-file artifacts/v2-p1/authorization.json`.
- **New task path — Fake Upstream smoke**:
  `python3 scripts/v4_p1_fake_task.py`.

The console does **not** expose a host-shell endpoint (`web_execution=false`).
Paid runs still require a new explicit authorization and short-lived key.

Fake Upstream result (zero paid calls):

- Conversation `273ccf4e-f5da-4873-b76a-38b8248a3a25`
- 8/8 tests
- key post-revoke **401**
- `real_llm_calls: 0`
- runtime stopped; history retained.

## 6. Browser and Integration Tests

Tool: **Chrome headless CLI** (Playwright is not installed in WSL).

`artifacts/v4-p1/browser_acceptance.json`: **9/9 PASS**

- five pages;
- MOCK filter (`1 row(s) shown`);
- optimizer evidence drawer;
- new-task plan API (`web_execution=false`, 3 options, fake result);
- health with `model_calls: 0`;
- zero secret hits in rendered DOM.

Six real screenshots are in `artifacts/v4-p1/screenshots/`.

### Overview

![Overview](screenshots/overview.png)

### Coding Agent with New Task Entry

![Coding Agent](screenshots/coding.png)

### Self-Evolution

![Self-Evolution](screenshots/evolution.png)

## 7. Metric Reconciliation

From original JSON only:

| Experiment | Calls | Tokens | Cost (US$) |
|---|---:|---:|---:|
| V1 | 11 | 61,828 | 0.0042934 |
| V2-P1 | 21 | 155,257 | 0.0092683 |
| V3-P1B | 33 | 238,776 | 0.01123463 |
| V3-P2B | 24 | 246,269 | 0.01315827 |
| V3-P2C | 24 | 202,300 | 0.01291042 |
| **Total** | **113** | **904,430** | **0.05086502** |

Role split: V1 11 Coder; V2-P1 9 Coder / 4 Reviewer / 8 Tester; V3-P1B 33
Coder; V3-P2B 24 Coder; V3-P2C 1 Optimizer + 23 Coder (13 v1, 10 v2).

V3-P2C: both arms 2/2 HardSuccess and 2/2 CompleteSuccess. Observed **-23.1%
calls, -28.6% tokens, -31.1% Coder cost**. One task, two runs per arm; not a
generalization claim. Gate: `REJECT_NO_STRICT_IMPROVEMENT`.

This 113 is the console-included real scope, not necessarily all project
history. Fake Upstream/Mock calls are separate.

## 8. Security Acceptance

- Console binds **127.0.0.1:8010** only.
- Unknown API/evidence and static traversal return **404**.
- No POST/PUT/DELETE; no shell endpoint.
- Headers: `X-Frame-Options: SAMEORIGIN`, `nosniff`, `no-referrer`,
  `no-store`.
- Browser DOM secret scan: **0 hits**.
- No new paid call; no Docker permission change.
- **Historical finding:** `artifacts/v2-p1/model_usage.json` contains LiteLLM
  **hashed virtual-key identifiers** in `api_key` 64-hex fields. No provider or
  master key. It is retained for audit and is not served to the browser; redact
  before publishing the repository.
- Full result: `security_check.json`.

## 9. No-Key Historical Replay

`scripts/start_evocode.sh` needs only `python3` and `curl`; it does not read
the provider/master key files and creates no virtual key.

`reproduction_check.json` started a second console with
`DEEPSEEK_API_KEY`, `LITELLM_MASTER_KEY`, and `OPENAI_API_KEY` removed from the
environment. All five pages and `/api/all` loaded; 0 model calls.

## 10. One-Command Start / Stop / Check

```bash
bash scripts/start_evocode.sh
bash scripts/check_evocode.sh
bash scripts/stop_evocode.sh
```

Verified:

- five pages and `/api/all` 200;
- `CHECK_RESULT=PASS`;
- Canvas / Agent Server / Gateway / Docker runtime up;
- stop → health down; restart → health up;
- artifact count and SkillStore hash preserved;
- no historical data deletion.

## 11. Source Implementation Map

`docs/implementation_map.md` maps the actual source:

- P1A client/key manager and typed errors;
- role definitions and prompts;
- workflow review/rework/test verification;
- `TaskSpec`, `SkillCondition`, `CoderEvalConfig`, `RunState`;
- SkillStore and trace adapters;
- console data functions/API routes;
- scripts, data structures, exceptions, and upstream boundaries.

`artifacts/v4-p1/implementation_map.md` is the delivery copy.

## 12. Open-Source Reuse and Original Contribution

Reused: OpenHands Canvas/Server/Docker runtime, LiteLLM/PostgreSQL, SkillOpt
reflection/gate/EditRecord/staging, Python standard library.

Original EvoCode: P1A integration, Coder/Reviewer/Tester protocol, frozen
evaluation fixtures, SkillStore, trace adapters, V3-P2C real self-evolution
experiment, V4 console, acceptance and metric reconciliation.

## 13. Final Documentation

- `README.md`
- `docs/system_design.md`
- `docs/implementation_map.md`
- `docs/final_acceptance.md`
- `docs/reproduction_guide.md`
- `docs/evaluation_summary.md`
- `docs/technical_architecture.md`
- `docs/interview_demo.md`
- `docs/upstream_vs_evocode.md`
- `artifacts/v4-p1/implementation_map.md`
- `artifacts/v4-p1/final_acceptance.json`
- `artifacts/v4-p1/browser_acceptance.json`
- `artifacts/v4-p1/metric_reconciliation.json`
- `artifacts/v4-p1/security_check.json`
- `artifacts/v4-p1/reproduction_check.json`

## 14. Real vs Mock Boundary

**Real:** V1 single agent, V2-P1 multi-agent, V3-P1B A/B/C, V3-P2B Ledger,
V3-P2C reflection/validation/gate.

**Mock/Fake:** V2-P0 rework, V3-P0 accept/rollback, V3-P2A backend probe, and
the V4-P1 new-task smoke. The new-task smoke uses real P1A/Docker but a fake
model; it validates the path, not capability.

**Rejected:** V3-P2C Candidate v2. Current skill is v1. Parser/Billing held-out
remain unused.

## 15. Remaining Issues

- Console is a read-only history product; new paid runs are Canvas/CLI, not a
  Web scheduler.
- Playwright is absent; Chrome headless CLI is the browser test tool.
- V3-P2B normal completion remains 0/2.
- V3-P2C candidate rejected; no capability gain.
- No statistical generalization from 2–4 runs.
- Historical hashed virtual-key identifiers need redaction before publication.
- Rootful Docker, writable rootfs, open egress, soft LiteLLM budget remain.

## 16. REAL_LLM_CALLS = 0

No paid provider call was made in V4-P1. No virtual key was created for a paid
model. LiteLLM SpendLogs since V4-P1 start: **0 calls, US$0.00**. The only new
task execution used Fake Upstream and is marked `FAKE_UPSTREAM`.

## 17. Interview Delivery Recommendation

Use the five-minute flow in `docs/interview_demo.md`:

1. Overview: real scope and honest limitations.
2. Coding Agent: real V1 trace, tools, diff, tests.
3. Multi-Agent: real roles; explicitly separate the MOCK rework.
4. Self-Evolution: real reflection → candidate → validation → rejection.
5. Evaluation: metrics and no cross-task claims.
6. New task entry: Canvas/CLI/Fake path; paid runs need authorization.
7. Close: mechanism proven, capability gain not proven.

Do not claim a multi-agent performance advantage from V1/V2 different tasks, or
a capability gain from V3-P2C's small-sample efficiency observation.

**No additional paid experiment, optimization loop, or scope expansion was
started.**
