# EvoCode V2-P0 Multi-Agent Workflow Report

**Date:** 2026-12-07 (Asia/Shanghai)  
**Branch:** `v2-p0`  
**Commit:** `3e6a6ab`  
**Tag:** `v2-p0`  
**Overall V2-P0 status:** **PASS** — offline / Fake Upstream only  
**Real LLM calls:** **0**  
**V1 conversation:** `6d62b508-9778-4bfb-a83e-3e4d047f6c98` — preserved

---

## 1. Executive Summary

V2-P0 implements a real executable multi-agent coding workflow:

```
Coder -> candidate diff/snapshot -> Reviewer -> (one) Coder rework
      -> Reviewer decision -> Tester (real tests) -> unified report
```

It uses the official OpenHands 1.66.0 P1A Conversation API and Docker runtime;
it does not reimplement the agent loop, LLM client, tool calling, conversation
manager, container runtime, or frontend.

What was actually verified:

- **16/16** deterministic offline control scenarios;
- **2/2 real P1A Docker integrations** (happy path and Reviewer-rework path),
  driven by the scripted **Fake Upstream** through the real OpenHands tool loop;
- Reviewer feedback returns to the **same Coder Conversation**; decisions
  `REQUEST_CHANGES -> APPROVE`; final **8/8** tests;
- Tester runs real `unittest`; the workflow verifies the command output, not
  the model's claim;
- **real LLM calls = 0**; no DeepSeek model was called;
- V1 conversation, tags, screenshots, and artifacts are preserved.

**Important limitation:** this is **Fake Upstream PASS**, not evidence of real
multi-agent LLM reasoning. V2-P1 real DeepSeek remains pending separate cost
authorization.

---

## 2. Git Branch / Commit / Tag

| Item | Value |
| - | - |
| Branch | `v2-p0` |
| Commit | `3e6a6ab` |
| Tag | `v2-p0` |
| Parent | `0f10de8` / `v1-p1c-r1` (`main`) |
| Working tree | clean |
| V1 tags | `v1-p0`, `v1-p1a`, `v1-p1a-r1`, `v1-p1b-deepseek`, `v1-p1b-ready`, `v1-p1c`, `v1-p1c-r1` |
| V1 artifacts | `artifacts/v1-p1b-deepseek/`, `artifacts/v1-p1c-r1/` preserved |

New code: 20 files / ~1,923 lines including tests and docs. No V1 file,
tag, screenshot, or conversation was deleted.

---

## 3. SDK 1.66.0 Actual Capability Audit

The local installed packages were inspected directly; the GitHub main
examples were not assumed to be version-compatible.

| Capability | Local 1.66.0 finding |
| - | - |
| Sub-agent registration | `openhands.sdk.subagent.schema.AgentDefinition` + registry |
| AgentDefinition fields | `name`, `description`, `model`, `tools`, `skills`, `system_prompt`, `permission_mode`, `max_iteration_per_run`, `max_budget_per_run`, `mcp_config`, `condenser`, `metadata` |
| File-based sub-agents | `openhands.sdk.subagent.load.load_agents_from_dir`; plugin formats |
| Task tool | `SUB_AGENT_TOOL_NAME = "task_tool_set"` |
| Agent Server registration | `StartConversationRequest.agent_definitions: list[AgentDefinition]` |
| Remote Agent Server | official Conversation API + Docker runtime |
| Conversation events | `MessageEvent`, `ActionEvent`, `ObservationEvent`, `ConversationStateUpdateEvent` |

The sub-agent system is real and usable for **in-conversation delegation**.
But in the Docker Agent Server runtime the sub-agent runs inside the parent
Conversation's **one container and shared `/workspace`**; there is no
per-subagent Conversation/container or frozen workspace. That cannot meet V2-P0's
requirements for independent role containers, read-only Reviewer, and a frozen
Tester candidate.

Full audit: `artifacts/v2-p0/upstream_audit.md`.

---

## 4. Adopted Open-Source APIs and Versions

| Area | API | Version |
| - | - | - |
| Agent loop / tools | OpenHands P1A Agent Server | 1.66.0 |
| Conversation | `POST /api/conversations`, `POST .../events/_gateway/run` | 1.66.0 |
| Events | `GET .../events/search` | 1.66.0 |
| Final answer | `GET .../agent_final_response` | 1.66.0 |
| Shell verification | `POST .../bash/execute_bash_command` | 1.66.0 |
| Runtime | P1A Docker `conversation_runtime=docker` | 1.66.0 |
| Model gateway | LiteLLM virtual keys | 1.112.1 |
| Offline model | existing Fake Upstream, extended with scripted tool sequences | EvoCode harness |

This is the explicitly allowed thin sequential adapter over the official Agent
Server API, chosen because the sub-agent path shares one parent workspace and
cannot provide the required per-role isolation.

---

## 5. New Code and Necessity

| File | Purpose |
| - | - |
| `evocode/roles.py` | Coder/Reviewer/Tester prompts, allowed tools, iteration limits |
| `evocode/p1a.py` | Thin P1A HTTP client + virtual-key lifecycle |
| `evocode/workflow.py` | Sequential state machine, workspace copies, review loop, test verification, JSON/Markdown export |
| `tests/v2_p0/fake_adapter.py` | Deterministic local role executor for control tests (not an LLM) |
| `tests/v2_p0/run_offline.py` | 16 offline scenarios |
| `scripts/v2_p0_integration.py` | Real P1A Docker + Fake Upstream happy/rework integrations |
| `demo/fixtures/warehouse-bugfix/` | More complex 8-test fixture (two related functions, baseline 6/2) |
| `docs/v2_multi_agent_architecture.md` | architecture and boundaries |
| `config/r1_litellm.yaml` | fake-coder/reviewer/tester aliases, cost 0 |
| `scripts/r1_fake_upstream.py` | scripted Coder/Reviewer/Tester tool sequences |

No module implements an agent loop, LLM client, tool registry, Docker runtime,
conversation manager, or UI. The fixture and the fake upstream are test assets.

---

## 6. Workflow and Data Flow

```
golden fixture (read-only)
        |
        v
coder/ (writable copy) --diff + tests--> Reviewer copy
        |                                      |
        |                                      v
        |                              APPROVE / REQUEST_CHANGES
        |                                      |
        |        REQUEST_CHANGES -> same Coder Conversation (one rework)
        |                                      |
        |                                      v
        |                              new Reviewer on reworked copy
        |                                      |
        v                                      v
tester/ (frozen candidate) <---------------- final APPROVE
        |
        v
real unittest -> workflow verification -> workflow_trace/review/test/report
```

Roles communicate through a Task Manifest, Git diff, Review JSON, and Test
Report. No two roles write the same workspace. The workflow is sequential; no
parallel agents.

`state.json` is written after Coder and after review rounds, enabling resume
without rerunning the Coder Conversation.

---

## 7. Three Agents' Actual Duties

| Role | Duty | Tools | Iterations |
| - | - | - | - |
| Coder | read repo, locate bug, edit source, run tests, report diff | `terminal`, `file_editor` | 12 |
| Reviewer | read task + diff + test output, check boundaries/regressions, output APPROVE/REQUEST_CHANGES, never edit | `terminal` only | 8 |
| Tester | run the real deterministic tests on the frozen candidate, do not modify tests/source | `terminal` only | 8 |

Coder is the only role with write access. The Reviewer and Tester each get a
dedicated copy of the candidate; their workspace changes are compared
before/after and fail the run if detected.

---

## 8. Role Context and Permission Boundaries

Each role is a separate official P1A Conversation with its own Docker
container, context, event stream, and Conversation ID:

**Happy integration**

- Coder: `ff06bc93-4b5b-4db5-88a6-8a84d2b2d558`
- Reviewer: `02199498-fdd5-4c0f-bfc0-b0da55e81fe3`
- Tester: `6571f0cb-b992-417e-a4d0-a84340dc7be9`

**Rework integration**

- Coder / Coder rework: `a4a7a814-6c8c-4f1c-a37e-7cd9ad5aadc4`
- Reviewer round 1: `afa09fdc-a19b-461d-8ac3-6dcc557a34f7`
- Reviewer round 2: `0516bb60-72b6-46f9-9f6f-cd521176a940`
- Tester: `04b74cca-e8b6-47f1-909c-6f434e1f9a28`

Role tools are enforced by the Conversation configuration, not just prompt
text. Reviewer and Tester have no `file_editor`.

---

## 9. Reviewer Feedback Closure

The real rework integration produced:

1. Coder initial candidate: one bad boundary edit; tests failed.
2. Reviewer round 1: `REQUEST_CHANGES` with a concrete comment.
3. The structured review JSON was sent to the **same Coder Conversation** with
   `REVIEW_FEEDBACK`.
4. Coder added the remaining edits and reran tests -> **8/8**.
5. Reviewer round 2: `APPROVE`.
6. Tester ran the final candidate -> **8/8**.

Trace: `workflow_trace.json`; decisions: `review_report.json`
(`["REQUEST_CHANGES", "APPROVE"]`); same Coder ID preserved across the rework.
Only one rework round is allowed.

---

## 10. Tester Real Test Evidence

The Tester uses a real terminal command; the workflow independently verifies
the workspace output.

| Item | Value |
| - | - |
| Before | `Ran 8 tests`, **6 passed / 2 errors**, exit 1 |
| After | `Ran 8 tests`, **OK**, exit 0 |
| Tester ran a test command | **true** |
| Changed files | only `warehouse/pricing.py` |
| Tests modified | **false** |
| Tester verdict | **PASS** |

The final candidate tests were run on a dedicated Tester workspace copy. The
workflow fails the run if the Tester skips the command, even if its text claims
success.

Evidence: `test_report.json`, `workflow_trace.json`,
`integration_rework/test_report.json`.

---

## 11. Offline Test Count and Results

`tests/v2_p0/run_offline.py` executed **16/16 PASS**:

1. Coder success
2. Reviewer approve
3. Reviewer request changes
4. Coder rework success
5. Coder rework fail
6. Tester pass
7. Tester fail
8. Agent timeout -> `TIMEOUT`
9. Model rate limit -> `RATE_LIMITED`
10. Token expired -> `AUTH_FAILED`
11. Partial run + resume (Coder not rerun)
12. Repeated execution / golden unchanged
13. Reviewer writes -> violation fail
14. Tester skips tests -> fail
15. Coder edits tests -> fail
16. V1 `shopcart` regression -> PASS

The 16 control tests use `FakeRoleAdapter` (local edits + real unittest; no
model). The 2 real Docker integrations use the Fake Upstream through the real
OpenHands agent/tool/Docker path. The distinction is explicit.

Evidence: `offline_tests.json`, `artifacts/v2-p0/offline/`.

---

## 12. Fault Injection and Recovery

| Fault | Result |
| - | - |
| Coder timeout | `TIMEOUT`, no Tester |
| Model 429 | `RATE_LIMITED`, recorded |
| Expired/401 key | `AUTH_FAILED`, recorded |
| Partial run | resume after Coder; Coder not rerun; final PASS |
| Reviewer edits candidate | detected, `FAIL`, Coder candidate unaffected |
| Tester skips tests | `FAIL` despite passing text |
| Coder edits tests | `FAIL` (tests modified) |
| Repeated run | both PASS; golden fixture hash unchanged |

The resume path loads `state.json`; the Coder Conversation ID is unchanged.

---

## 13. Trace and Result Export

Each role record contains:

- role, Conversation ID, model, status, final response;
- full official events and tool calls;
- diff, real tests, usage, duration, error.

Top-level deliverables:

- `artifacts/v2-p0/workflow_trace.json` — rework run, all roles/events;
- `artifacts/v2-p0/workflow_trace_happy.json` — happy run;
- `artifacts/v2-p0/review_report.json`;
- `artifacts/v2-p0/test_report.json`;
- `artifacts/v2-p0/security_check.json`;
- `artifacts/v2-p0/upstream_audit.md`;
- `artifacts/v2-p0/run_manifest.json`;
- `artifacts/v2-p0/workflow_run.md`;
- `artifacts/v2-p0/integration_happy/`, `integration_rework/`.

---

## 14. Security Regression

| Check | Result |
| - | - |
| Role containers | official P1A Docker conversations |
| User | `1001:1001` |
| Privileged | false |
| Cap drop | `ALL` |
| no-new-privileges | true |
| 1 GiB / 1 CPU / 128 PIDs | yes |
| Docker socket | **no** |
| DeepSeek key in container env | **no** |
| LiteLLM master key in container env | **no** |
| Provider key in V2 conversation artifacts | **no** |
| Virtual keys | fake-model-scoped; revoked by workflow |
| Host mounts | dedicated `.runtime/v2-p0` copies only; no V1/golden/project mount |
| New privileges | none |

Residual, disclosed: the P1A container has its normal per-container session
secrets (`OH_SESSION_API_KEYS_0`, `OH_SECRET_KEY`), inherited from V1; these are
not the DeepSeek provider key or the LiteLLM master key. Rootful Docker and
open egress remain as in V1.

---

## 15. V1 Preservation

| Item | Status |
| - | - |
| V1 Conversation `6d62b508-9778-4bfb-a83e-3e4d047f6c98` | **200 / finished / 33 events** |
| V1 tags | `v1-p1b-deepseek`, `v1-p1c`, `v1-p1c-r1`, etc. intact |
| `artifacts/v1-p1b-deepseek/` | preserved |
| `artifacts/v1-p1c-r1/` | preserved, including all V1 screenshots |
| V1 runtime | missing (stopped; not deleted; `can_resume=true`) |
| V1 conversation deletion | **none** |
| V1 UI screenshots | not modified |

The V2 work is on the new `v2-p0` branch; `main` remains at `0f10de8`.

---

## 16. Real Model Call Count

**REAL_LLM_CALLS = 0.**

- No DeepSeek request was made.
- No real DeepSeek key was used or reused.
- The V2 integrations used the existing Fake Upstream and fake-model-scoped
  virtual keys.
- The fake aliases had 9 logged calls and **US$0.00** cost.
- The real tool loop, Docker containers, events, and test commands are real;
  the model decisions are scripted fake responses.

Therefore this report does **not** claim real multi-agent LLM reasoning.

---

## 17. Actual Resource Consumption

| Item | Value |
| - | - |
| Offline control tests | 16 |
| Real P1A Docker integrations | 2 (happy, rework) |
| Real LLM calls | **0** |
| Fake Upstream calls logged | 9 (fake-coder-rework 3, fake-reviewer-auto 4, fake-tester 2) |
| Fake model spend | **US$0.00** |
| Rework Coder role usage | 6,000 prompt / 6,000 completion (fake) |
| Reviewer usage | 2,000 / 2,000 (fake) |
| Tester usage | 2,000 / 2,000 (fake) |
| Role conversations | happy 3; rework 2 reviewers + 1 coder + 1 tester |
| Role Docker containers | separate per Conversation; inspected `3e8557f8cc90` (Coder) |
| V1 preserved events | 33 |
| V1 real historical calls | previous V1 evidence only; **0 this round** |

---

## 18. FAIL / PARTIAL / PASS

**V2-P0: PASS** for the offline/control plane and real Docker tool loop with
the Fake Upstream.

| Criterion | Status |
| - | - |
| V1 Web Demo preserved | PASS |
| SDK multi-agent capability verified | PASS |
| Minimal orchestration selected | PASS (official P1A API) |
| Independent role definitions | PASS |
| Offline multi-agent flow actually executed | PASS (16/16) |
| Reviewer feedback returns to Coder | PASS |
| Tester actually runs deterministic tests | PASS (8/8) |
| Failure and recovery paths tested | PASS |
| Structured task report | PASS |
| Changes limited to EvoCode workspace | PASS |
| Upstream reuse boundary clear | PASS |
| No unauthorized real model call | PASS (0) |

**Explicit caveat:** the real multi-agent LLM capability is **not** claimed as
verified. V2-P0 proves the orchestration/tool/verification path with a fake
upstream; V2-P1 must repeat it with real DeepSeek.

---

## 19. V2-P1 Real Multi-Agent Demo Recommendations

1. Obtain a new explicit paid-run authorization; do not reuse V1 or V2-P0
   authorization.
2. Create new short-lived LiteLLM keys scoped to `evocode-deepseek`; one
   concurrency; a documented call/token/cost budget; prefer a provider-side
   hard quota because LiteLLM `max_budget` is soft.
3. Run the same workflow with real DeepSeek for Coder/Reviewer/Tester; keep the
   role prompts and tool allowlists, but expect less predictable Reviewer JSON
   and add stricter parsing/retry limits.
4. Use the dedicated `warehouse-bugfix` fixture for the real demo; verify the
   Coder's real diff, the Reviewer's real decision, and the Tester's real 8/8.
5. Keep the three real role Conversations and their events; capture real token
   usage and cost; revoke keys; verify 401.
6. Do not start V2-P1 from this task. It requires a new authorization and a
   new report.
7. The OpenHands sub-agent path remains a V2-P1 evaluation option if per-role
   container/workspace isolation is added upstream; the current Docker runtime
   shares the parent workspace, so the API orchestrator remains the reliable
   path for this workflow.

---

## Appendix: Top-Level Evidence

| File | Meaning |
| - | - |
| `workflow_trace.json` | rework run: roles, events, IDs, review rounds |
| `workflow_trace_happy.json` | happy run |
| `review_report.json` | REQUEST_CHANGES -> APPROVE |
| `test_report.json` | 6/2 -> 8/8; Tester ran; tests unchanged |
| `security_check.json` | V1, role, container, fake/real facts |
| `offline_tests.json` | 16/16 control scenarios |
| `integration_results.json` | 2/2 real Docker integrations |
| `upstream_audit.md` | OpenHands 1.66.0 capability audit |
| `run_manifest.json` | final run config/results |
| `workflow_run.md` | human-readable run summary |
| `integration_happy/`, `integration_rework/` | per-run traces/reports |
| `docs/v2_multi_agent_architecture.md` | architecture and boundaries |
