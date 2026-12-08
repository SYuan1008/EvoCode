# EvoCode V2 Multi-Agent Architecture

Status: **V2-P0 PASS (offline / Fake Upstream only; real LLM calls = 0)**  
Branch: `v2-p0`  
V1: conversation `6d62b508-9778-4bfb-a83e-3e4d047f6c98` and tags
`v1-p1b-deepseek`, `v1-p1c-r1` are preserved.

## 1. Purpose

A real, executable coding workflow:

```
Coder -> diff/candidate snapshot -> Reviewer -> (one) Coder rework
      -> Reviewer decision -> Tester (real tests) -> Final report
```

It is intentionally sequential: one role container at a time, no parallel
agents, no shared writable candidate.

## 2. Reuse boundary

The workflow uses the official OpenHands 1.66.0 APIs:

- P1A Agent Server `POST /api/conversations`, `POST .../events/_gateway/run`,
  `GET .../events/search`, `GET .../agent_final_response`,
  `POST .../bash/execute_bash_command`;
- P1A Docker conversation runtime;
- OpenHands tool loop, tool registry (`terminal`, `file_editor`), LLM client,
  Conversation manager, event stream;
- LiteLLM virtual keys.

No agent loop, tool implementation, model client, container runtime, or
frontend was rewritten. The new code is a thin sequential control plane.

The 1.66.0 sub-agent system was audited (`AgentDefinition`, registry,
`task_tool_set`, `StartConversationRequest.agent_definitions`, file-based
loaders). It runs sub-agents **inside the parent conversation's one
container/workspace** and cannot provide separate frozen role workspaces or
per-role Docker containers. V2-P0 therefore uses the explicitly allowed thin
Agent Server adapter. See `artifacts/v2-p0/upstream_audit.md`.

## 3. Code map

| Path | Purpose |
| - | - |
| `evocode/roles.py` | Coder/Reviewer/Tester prompts, tool allowlists, iteration limits |
| `evocode/p1a.py` | Thin P1A HTTP client + LiteLLM virtual-key lifecycle |
| `evocode/workflow.py` | Sequential state machine, workspace copies, handoff, review loop, test verification, artifacts |
| `tests/v2_p0/fake_adapter.py` | Deterministic local role executor for control-flow tests (not an LLM) |
| `tests/v2_p0/run_offline.py` | 16 offline scenarios |
| `scripts/v2_p0_integration.py` | Real P1A Docker + scripted Fake Upstream happy/rework runs |
| `demo/fixtures/warehouse-bugfix/` | More complex pure-Python fixture (two related functions, 8 tests, baseline 6/2) |
| `demo/repositories/python-bugfix-demo/` | V1 regression fixture (unchanged) |
| `artifacts/v2-p0/` | trace, review, test, security, audit, report |

## 4. Roles and permissions

| Role | Tools | Write? | Max iterations | Output |
| - | - | - | - | - |
| Coder | `terminal`, `file_editor` | yes | 12 | candidate + tests + diff |
| Reviewer | `terminal` | no | 8 | JSON `APPROVE` / `REQUEST_CHANGES` |
| Tester | `terminal` | no | 8 | real tests; workflow verifies actual output |

Each role gets its own P1A Conversation and Docker container. Reviewer and
Tester work on **copies** of the Coder candidate; they never write the Coder
workspace. The Tester copy is a frozen final candidate.

The Reviewer's workspace is compared before/after the role. Any change
(tracked or untracked) is a violation and fails the run; the final candidate
stays in the Coder workspace.

## 5. Workspaces and data flow

```
fixture (golden, read-only) --copy--> coder/
coder/ --diff/snapshot--> reviewer/  (copy)
coder/ --diff/snapshot--> reviewer2/ (after rework)
coder/ --snapshot--> tester/         (frozen final candidate)

Task Manifest -> Coder
Coder diff + real test output -> Reviewer
Review JSON -> (if REQUEST_CHANGES) same Coder conversation
reworked diff + tests -> Reviewer2
final diff + tests -> Tester
Review + Tester + workflow checks -> workflow_trace/review/test/report
```

The Coder rework is sent to the **same Coder Conversation**, preserving its
context. The second Reviewer is a new Conversation. One rework round maximum.

## 6. State and artifacts

Each role record contains:

- role, Conversation ID, model, status, final response;
- full official event list and tool calls;
- diff, tests, duration, usage, error.

The workflow writes:

- `run_manifest.json` — task/config/status/test summary;
- `workflow_trace.json` — roles/events/IDs/review rounds;
- `review_report.json` — every decision and comments;
- `test_report.json` — before/after real command output;
- `security_check.json` — role/container/V1/fake-vs-real facts;
- `report.md` — run summary.

`state.json` under the run directory enables `--resume` after Coder. A resumed
run does not rerun the Coder conversation.

## 7. Review loop

1. Coder produces candidate and diff.
2. Reviewer reads the diff and actual test output; no file write.
3. If `REQUEST_CHANGES`, the structured JSON is sent to the same Coder
   conversation with `REVIEW_FEEDBACK`.
4. Coder gets one rework and reruns tests.
5. A new Reviewer reviews the rework.
6. If approved, Tester runs the final candidate.

The real rework integration produced
`REQUEST_CHANGES -> APPROVE` with the same Coder Conversation ID
`a4a7a814-...`; the Tester then passed 8/8.

## 8. Tester truthfulness

The Tester must run a terminal test command. The workflow additionally:

- runs the real unittest command on the Tester workspace;
- parses `Ran N tests` / `OK` / `FAILED`;
- verifies test files are unchanged;
- verifies only source `.py` files changed;
- fails if the Tester did not execute a test command, even if its final text
  claims success.

The V2-P0 real test report: before `6 passed / 2 errors`; after `8/8 OK,
exit 0`; changed only `warehouse/pricing.py`; tests unchanged.

## 9. Fake Upstream vs real LLM

V2-P0 uses **only** the existing Fake Upstream plus deterministic local role
execution:

- 16 offline control scenarios use `FakeRoleAdapter` (local edits + real
  unittest; no model).
- 2 real P1A Docker integrations use the Fake Upstream's scripted Coder,
  Reviewer, and Tester tool sequences through the real OpenHands tool loop,
  Docker runtime, events, and test commands.
- `REAL_LLM_CALLS = 0`. No DeepSeek model was called. No real DeepSeek key
  was used. The fake keys are model-scoped and revoked.

Therefore **Fake Upstream PASS is not evidence of real multi-agent model
reasoning**. The real tool execution path, role order, state separation,
handoff, review loop, error paths, and report export are verified.

## 10. Error and recovery semantics

| Condition | Status |
| - | - |
| Coder tests fail but diff exists | continue to Reviewer; Reviewer may reject |
| Reviewer REQUEST_CHANGES | one Coder rework, then new Reviewer |
| Coder rework fails | FAIL; Tester still may run; report includes evidence |
| Tester tests fail | FAIL |
| Coder/Reviewer/Tester timeout | `TIMEOUT` |
| Model 429 | `RATE_LIMITED` |
| Token expired/401 | `AUTH_FAILED` |
| Resume after Coder | load `state.json`; skip Coder; continue |
| Reviewer writes | detect before/after; fail; final candidate unaffected |
| Tester skips tests | fail even if output claims pass |
| Coder edits tests | fail |

## 11. Security

- Role containers use the V1 P1A Docker runtime: uid `1001:1001`, cap-drop
  `ALL`, no-new-privileges, 1 GiB / 1 CPU / 128 PIDs, no Docker socket.
- Mounts are dedicated role workspaces under `.runtime/v2-p0/...`, plus the
  normal P1A persistence/worktrees/conversation state. No golden/V1/project
  mount.
- The container has the normal P1A per-container session/secret env
  (`OH_SESSION_API_KEYS_0`, `OH_SECRET_KEY`); the provider DeepSeek key and
  LiteLLM master key are **not** present.
- Fake model-scoped virtual keys are revoked by the workflow. No real provider
  key is in any role workspace or conversation artifact.
- V1 conversation `6d62b508` is untouched (200/finished/33 events); V1 tags and
  artifacts unchanged.

## 12. Limitations and V2-P1 plan

- V2-P0 does not demonstrate real LLM reasoning; V2-P1 must use
  `deepseek-flash` through LiteLLM with a new explicit cost authorization,
  new short-lived keys, one concurrency, and a hard provider quota if possible.
- The fake upstream's scripted decisions are deterministic; real Reviewer
  decisions may be less predictable and need stricter JSON parsing/guardrails.
- The sub-agent 1.66.0 path is real but single-container; a future V2-P1 may
  compare it with the API orchestrator if per-role isolation can be added.
- The P1A session key in the container is inherent to the V1 runtime; no new
  model key permission is granted.


## V2-P1 real-run readiness

V2-P1 adds the real-model guardrails while preserving the V2-P0 architecture:

- Reviewer strict JSON: `decision`, `issues`, `reasoning_summary`,
  `suggested_actions`, `risk`; invalid JSON gets exactly one format-repair
  request; still invalid -> `REVIEW_FORMAT_FAILED`; never default APPROVE.
- Reviewer/Tester workspaces are frozen copies; before/after diff/status
  detect writes. The Tester additionally runs on a fresh verification copy;
  the workflow uses that independent result, not the Tester's claim.
- `WorkflowConfig.budget_guard` can stop the workflow with
  `BUDGET_EXCEEDED` after a role; the real runner enforces call/cost/time caps
  against LiteLLM spend.
- `scripts/v2_p1_real.py --check` is a zero-cost preflight. A real run requires
  an explicit `authorization.json` with operator, scope, `max_calls`,
  `max_cost_usd`, and `max_seconds`; the script refuses otherwise.
- V2-P1 zero-cost regression: 21/21 local control scenarios; real Docker +
  Fake Upstream regression 2/2. Real LLM calls remain 0 until authorization.
