# EvoCode V3-P0 Self-Evolution Integration Report

**Branch:** `v3-p0`  
**Base:** `bc703ea` / `v2-p1`; V2-P1 ready tag preserved  
**Status:** **MOCK_GATE_PASS** — engineering loop complete; real skill improvement **not** claimed  
**REAL_LLM_CALLS:** **0**

## 1. Git Branch / Commit / Tag

V2-P1 result commit `bc703ea`, tag `v2-p1`; `v2-p1-ready` preserved.
V1 tags and `v1-p1c-r1` preserved. V3 development is on `v3-p0`, based on the
V2-P1 result. V3 commit/tag is created after this report.

## 2. V2-P1 Evidence and Security Audit

- Three real role Conversations remain `finished`:
  `d220c79c-1a07-493f-84fa-eda7b4e89111` (Coder),
  `f3d08803-443f-46af-9b82-2aced715e4a2` (Reviewer),
  `00c6e549-09f8-44e0-9d4a-1bf5f5ad3fe6` (Tester).
- V1 `6d62b508-9778-4bfb-a83e-3e4d047f6c98`: 200 / finished / 33 events.
- The V2-P1 report's Docker section was `null` because the final report was
  regenerated **after** stopping the role runtimes. The actual V2-P1 container
  audit was captured before stop: `ec77a489d3f4`, uid `1001:1001`,
  cap-drop `ALL`, no-new-privileges, no Docker socket, no DeepSeek/master key.
  This is a report/field overwrite bug, not missing data, and is not a V2-P0
  result. It is restored and labeled in `artifacts/v2-p1/security_check.json`.
- No plaintext long-lived keys were found in `artifacts/v2-p1/`.

## 3. SkillOpt Version, License, Source

| Item | Value |
| - | - |
| Project | `microsoft/SkillOpt` |
| Version | `v0.2.0` (stable tag) |
| Commit | `e4ea6a6771e797ef820cdd8bfea64c57e0481065` |
| License | MIT |
| Source | GitHub tag v0.2.0; installed from PyPI `skillopt==0.2.0` |
| Engine used | `skillopt_sleep` v0.2.0 (`MockBackend`, `run_sleep_cycle`, gate, staging, adopt) |
| Install | isolated `.runtime/v3-p0/skillopt-venv` |

## 4. Code Directly Reused from SkillOpt

- `skillopt_sleep.types.TaskRecord` / `SleepReport` / `EditRecord`;
- `skillopt_sleep.backend.MockBackend` (attempt, judge, reflect);
- `skillopt_sleep.cycle.run_sleep_cycle` (harvest→mine→replay→consolidate→stage);
- `skillopt_sleep.gate` held-out validation gate;
- `skillopt_sleep.staging` (proposal, backup, adopt);
- config/state management.

No SkillOpt optimizer, reflection, text-edit, gate, or model-client code was
reimplemented.

## 5. EvoCode-Added Code

| File | Purpose |
| - | - |
| `evocode/evolution/trace_adapter.py` | OpenHands/P1A artifacts → SkillOpt-Sleep `TaskRecord`s; source IDs; train/val/test split |
| `evocode/evolution/mock_backend.py` | adds EvoCode coding rules to SkillOpt's rule table (thin) |
| `evocode/evolution/skill_store.py` | explicit version ledger, candidates/accepted/rejected, current pointer, rollback |
| `evocode/evolution/run_evolution.py` | thin glue: trace → SkillOpt-Sleep → gate → adopt → version → injection |
| `evocode/roles.py` | Coder prompt loads `skills/coder/current.json` and injects the accepted skill |
| `tests/v3_p0/run_tests.py` | 15 zero-cost checks |
| `docs/v3_self_evolution.md` | design/limitations |
| `skills/coder/` | baseline, accepted, candidates, rejected, history |

The trace adapter is the only OpenHands-specific layer; SkillOpt has no native
OpenHands conversation backend. This is documented rather than assumed.

## 6. Source Agent Traces

| Source | Artifact | Use |
| - | - | - |
| V1-P1B-DeepSeek | `artifacts/v1-p1b-deepseek/agent_trace.json` + diff/tests | train, boundary/scope rules |
| V1-P1C-R1 | `artifacts/v1-p1c-r1/agent_trace.json` + diff/tests | train, boundary/review rules |
| V2-P1 | `artifacts/v2-p1/workflow_trace.json` + diff/tests/review | train + cross-task review/type/early-return rules |

Trace hashes, source IDs, and Conversation IDs are in `source_traces.json`.
No hidden test answers or reference patches were copied into the skill.

## 7. Candidate Skill Generation

SkillOpt-Sleep `run_sleep_cycle` with `backend="mock"`, seeded real/derived
tasks, and the EvoCode rule table. The mock optimizer reads failed task rules
and proposes bounded add edits; the real SkillOpt gate evaluates them on
validation tasks. Two generations were produced:
`skills/coder/candidates/candidate_1.md` (first run, rejected) and
`skills/coder/candidates/candidate_2.md` (accepted). The accepted proposal is
staged by SkillOpt and adopted into the live baseline.

## 8. Skill Version Management

`SkillStore` records: version, parent_version, source_trace_ids,
training_task_ids, validation_task_ids, content_hash, validation_score,
accepted/rejected, rejection_reason, created_at. Baseline v0 is snapshotted;
accepted v1 is current. `history.json` is the ledger.

## 9. Validation Gate

SkillOpt's held-out gate compared baseline **0.000** with candidate **1.000**
on validation tasks (mock deterministic); action `accept_new_best`. Test tasks
are held out and never used to write the skill. Gate reject and degradation
paths were exercised separately.

## 10. Accept / Reject / Rollback Tests

- Accept: `accept_new_best`, v1 accepted and adopted.
- Reject (no improvement): no new edits → reject.
- Reject (degradation/harmful): harmful rule rejected, not published.
- Rollback: v1 → v0 → v1 hashes restored (`rollback_ok=true`).
- Rejected candidates are not published.

## 11. Coder Skill Injection

`coder_prompt()` loads the accepted skill via
`skills/coder/current.json` and inserts a
`## Learned Coder Skill (validated...)` block. Test evidence:
`skill_loaded=true`, `skill_in_prompt=true`, skill SHA-256 prefix
`6ec359025b1ea36d`, prompt SHA-256 prefix `4f75f930f81ae3b9`.
This is a configuration/prompt audit, not a claim of real model improvement.

## 12. Offline Tests and Results

`MOCK_GATE_PASS` — **15/15**:

trace parse; source trace IDs; candidate generated; version record; gate
accept; gate reject (no improvement); gate reject (degradation); rejected not
published; accepted read; rollback; skill injection; failure recovery; re-run
does not alter old evidence; golden/validation fixtures untouched; no real LLM
calls.

## 13. Train / Validation / Test Split

- Train: 4 real-trace tasks (V1-P1B, V1-P1C, V2-P1, V2 multi-agent review).
- Validation: `val-shopcart`, `val-warehouse` (independent simple fixtures).
- Held-out test: `test-inventory`, `test-orders` (independent fixture
  clusters under `demo/fixtures/inventory-bugfix` and
  `demo/fixtures/orders-bugfix`; not numeric variants of the training defect).
- The mock gate does not execute these fixtures; the checks verify they exist,
  are held-out task IDs, and were not modified by the V3 run.
- No test task was used to write the skill.

## 14. Real Model Calls

**0.** The entire V3-P0 cycle uses SkillOpt-Sleep `MockBackend`; no DeepSeek or
other provider request was made. No API key was used.

## 15. Security

- No provider/LiteLLM master key in the skill, tasks, or V3 artifacts.
- SkillOpt staging redacts secret-like strings.
- V1 6d62b and V2-P0/V2-P1 evidence preserved.
- Golden fixtures and validation tests not modified.
- No new Docker/network/privilege expansion.

## 16. V1 / V2 Preservation

V1 6d62b: 200/finished/33 events; V1 tags/artifacts intact. V2-P0 `3e6a6ab` /
`v2-p0` intact. V2-P1 result `bc703ea` / `v2-p1`; `v2-p1-ready` preserved.
Three V2-P1 Conversations preserved.

## 17. What This Cannot Prove

This is **MOCK_GATE_PASS**, not REAL_SKILL_IMPROVEMENT. The deterministic mock
shows the engineering loop and gate mechanics; it does not show that a real
LLM agent becomes better with the skill. The sample is tiny and not
statistically significant. V3-P1 must test real Coder runs under no-skill /
baseline-skill / optimized-skill conditions with the same model, tasks, budget,
and tests.

## 18. V3-P1 Real Experiment Proposal

A. no skill; B. baseline skill; C. optimized skill. Use the same
`deepseek-flash` model, same paired tasks, same budget/tests. Record success
rate, test pass rate, calls, tokens, cost, wall time, unrelated edits, and
regression risk. Require the new skill to be actually loaded (event/config
evidence) and independently validated. Reject/rollback if no improvement.
Requires a new explicit cost authorization. Do not start automatically.

## 19. PASS / PARTIAL / FAIL

**MOCK_GATE_PASS (engineering PASS; real skill improvement NOT verified).**

- Engineering pipeline: PASS.
- Real LLM calls: 0.
- Real SkillOpt improvement: NOT CLAIMED.
- V3-P1: pending new authorization.
