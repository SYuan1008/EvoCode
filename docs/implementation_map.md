# EvoCode Implementation Map (V4-P1)

This is a code-level map for the interview knowledge handbook. It follows the
actual source, not a conceptual diagram.

## Entry points

| Entry | File | Behavior |
|---|---|---|
| Unified product | `scripts/start_evocode.sh` | starts `apps/evocode_console/server.py` on `127.0.0.1:8010`; no model key |
| Health | `scripts/check_evocode.sh` | GETs five pages, `/api/all`, Canvas/P1A/gateway; no model |
| Stop | `scripts/stop_evocode.sh` | kills console PID only; retains data |
| Real multi-agent | `scripts/v2_p1_real.py` | requires authorization file; Coder/Reviewer/Tester |
| New-task Fake | `scripts/v4_p1_fake_task.py` | P1A/Docker + Fake Upstream; 0 paid calls |
| Real self-evolution | `scripts/v3_p2c_reflect.py`, `v3_p2c_validate.py` | historical; requires authorization |
| Acceptance | `scripts/v4_p1_security.py`, `v4_p1_repro.py`, `v4_p1_metrics.py` | zero-cost |

## `evocode/p1a.py`

| Symbol | Input | Output / behavior |
|---|---|---|
| `AgentServerError` | message | base runtime error |
| `RoleTimeout` | message | role timeout |
| `RoleRateLimited` | message | 429 |
| `RoleAuthFailed` | message | 401/403 |
| `P1AClient.create(workspace, model, virtual_key, tools, max_iterations, max_budget_per_run)` | local workspace, model, key | POST `/api/conversations`; returns conversation id; sends `conversation_runtime=docker`, 1g/1cpu, no retries |
| `P1AClient.send(cid, text)` | prompt | POST `/events/_gateway/run`; maps 401/429/5xx to typed errors |
| `P1AClient.get(cid)` | cid | GET conversation; execution status and stats |
| `P1AClient.events(cid)` | cid | GET event search (limit ≤100) |
| `P1AClient.final_response(cid)` | cid | GET agent final response |
| `P1AClient.shell(cid, command)` | command | POST bash endpoint; used only by trusted runner |
| `P1AClient.interrupt/delete` | cid | best-effort cleanup |
| `LiteLLMKeys.create(alias, model, duration, rpm, max_parallel, max_budget)` | model scope | POST `/key/generate`; returns short-lived virtual key |
| `LiteLLMKeys.check(key)` | key | GET `/v1/models`; 200 or 401 |
| `LiteLLMKeys.revoke(key)` | key | POST `/key/delete` |
| `_redact` | request body | redacts key fields before logging |

Data: `requests` list (redacted wire requests), `created` keys.

## `evocode/roles.py`

| Symbol | Value |
|---|---|
| `CODER` | tools `terminal,file_editor`; max_iterations 12 |
| `REVIEWER` | tools `terminal`; max_iterations 8 |
| `TESTER` | tools `terminal`; max_iterations 8 |
| `load_coder_skill()` | reads `skills/coder/current.json`, falls back to `baseline.md` |
| `coder_prompt(task, fixture, skill=None)` | injects skill between task and rules; only Coder gets write tools |
| `reviewer_prompt(task, fixture, diff, test_output)` | strict JSON schema `decision/issues/reasoning_summary/suggested_actions/risk`; no reference answer |
| `tester_prompt(task, fixture)` | requires actual test command/result, no source/test edits |

Reviewer JSON is parsed in `workflow._parse_review`; invalid values are
rejected, not defaulted to APPROVE.

## `evocode/workflow.py`

| Symbol | Input | Output / behavior |
|---|---|---|
| `BudgetExceeded` | — | raised when external budget guard returns false |
| `WorkflowConfig` | fixture/task/run dirs, model aliases, key manager, timeouts, scenario | frozen run config |
| `RunState` | run_id | status, role results, review rounds, final status |
| `_prepare()` | fixture | fresh Coder workspace copy, baseline diff/tests |
| `_copy_candidate()` | source | independent Reviewer/Tester workspace; freeze tests for Tester |
| `_key_for(role)` | role | role-specific alias, short duration, max_parallel=1 |
| `P1ARoleAdapter.run_role()` | role/workspace/prompt/key | creates independent conversation, sends prompt, collects events/tools/diff/tests/usage |
| `Workflow._review_candidate()` | candidate/diff/test output | one Reviewer turn; if invalid JSON, one repair turn in same conversation; parse or fail |
| `Workflow` main run | — | Coder → Reviewer → optional Coder rework → new Reviewer → Tester → external test verification |
| `_freeze()` | workspace | fingerprints test files to detect tampering |
| `_tests()` | workspace | runs `python3 -m unittest discover -s tests -v`; actual exit/output |

Failure behavior: Reviewer invalid JSON fails closed; Tester cannot modify
source/tests; workflow trusts external test command, not the model narrative.

## `evocode/evaluation/`

| File | Key symbols | Purpose |
|---|---|---|
| `task_manifest.py` | `TaskSpec`, `run_tests_dir`, `REFERENCE_FIXES` | task definitions, deterministic test runner, reference fixes kept outside agent workspace |
| `skill_conditions.py` | `SkillCondition`, `freeze_conditions`, `condition_from_skill`, `assert_condition_injection` | frozen prompt/skill hashes; A/B/C conditions; candidate prompt injection |
| `coder_eval.py` | `CoderEvalConfig`, `CoderEvalRunner`, `extract_usage`, `extract_tool_calls`, `_container_audit` | real/fake Coder run, tests, diff, event/injection hash, container evidence |
| `v3p2_tasks.py` | `SPECS`, `build_manifest`, `dataset_audit`, `fix_*` | four frozen tasks, initial-failure/known-good, split audit |
| `fake_p1a.py` | `FakeP1AClient` | offline wire-level P1A fake; C only applies local fix; tests plumbing, not model |

`CoderEvalRunner.run_one` output: status, tests before/agent/after, changed
files, tests_modified, unrelated_changes, diff, usage, conversation id, key
alias, injection, container audit, events, model calls.

## `evocode/evolution/`

| File | Key symbols | Purpose |
|---|---|---|
| `skill_store.py` | `SkillStore.accept/reject/rollback/current/read/candidate` | versioned skill ledger; accepted vs rejected; current pointer |
| `trace_adapter.py` | `collect`, `build_tasks`, `build_training_corpus` | V1/V2 real traces to SkillOpt TaskRecords |
| `v3p2_trace_adapter.py` | `collect`, `build_tasks`, `build_training_corpus` | V3-P1B traces; strips references; all-success caveat |
| `mock_backend.py` | deterministic backend | offline tests only |
| `run_evolution.py` | V3-P0 orchestration | mock accept/rollback evidence |

`SkillStore.current.json` currently `{"version":1,"file":"v1.md"}`; v2 lives
in `rejected/v2.md` and must not be promoted.

## `apps/evocode_console/data.py`

| Function | Input | Output |
|---|---|---|
| `clean(value)` | arbitrary artifact text | redacts key-like strings and key fields |
| `rj`, `read` | artifact path | parsed JSON/plain text |
| `http_status` | URL | status or None; 2s timeout |
| `p1a_info` | P1A key file | version/runtime/tools; no key exposed |
| `status` | — | Canvas/P1A/gateway/Docker status |
| `cost_overview` | model/usage artifacts | real rows and totals, fake row |
| `skill` | SkillStore files | current content/hash/history/rejected v2 |
| `overview` | all above | stats/architecture/services/costs/history |
| `run_plan` | artifacts + constants | Canvas/CLI/Fake options; `web_execution=false`; fake task result |
| `coding` | V1 artifacts | timeline (first 4 events + expandable rest), diff, tests, usage, run plan |
| `workflows` | V2-P1/V2-P0 artifacts | roles, review, test, diff, MOCK rework |
| `_eval_rows` | V1/V2/V3 artifacts | normalized 16 rows |
| `evaluation` | rows | filters/notes/legend |
| `evolution` | V3-P2C + V3-P0 artifacts | traces/reflection/candidate/validation/gate/mock |
| `evidence(id)` | whitelisted id | sanitized raw evidence |

## `apps/evocode_console/server.py`

| Symbol | Behavior |
|---|---|
| `Handler._send` | status/content-type/length/no-store/security headers |
| `Handler._static` | resolves under `static/`, rejects traversal |
| `Handler.do_GET` | `/health`, `/api/all`, `/api/evidence/<id>`, `/api/<section>`, `/api/run/plan`, pages, `/assets/*` |
| `Handler._json` | serializes sanitized data |
| `main` | `ThreadingHTTPServer("127.0.0.1", 8010)` |

Unknown API/evidence returns 404. There is no POST/PUT/DELETE handler.

## Scripts

| Script | Purpose |
|---|---|
| `start_evocode.sh` | no-key console start; health wait |
| `check_evocode.sh` | pages/API/Canvas/P1A/gateway/Docker check; 0 model calls |
| `stop_evocode.sh` | kill PID; no data deletion |
| `v2_p1_real.py` | real multi-agent workflow, authorization gate |
| `v4_p1_fake_task.py` | new-task path, P1A/Docker/Fake Upstream, 8/8, key 401 |
| `v3_p2c_reflect.py` | real SkillOpt reflection (historical) |
| `v3_p2c_validate.py` | real Scheduler validation (historical) |
| `v4_p1_metrics.py` | recompute 113/904430/0.05086502 and P2C percentages |
| `v4_p1_security.py` | HTTP/path/key/history checks |
| `v4_p1_repro.py` | clean-env history mode + pinned config + check |
| `v4_p1_browser_acceptance.ps1` | Chrome headless DOM/screenshots |

## Data structures

- `TaskSpec`: id, path, split, initial state, known-good, task/tests hashes.
- `SkillCondition`: key/label/skill hash/prompt hash/block hash.
- `WorkflowConfig`: fixture/task/run dirs, role aliases, key policy, budgets.
- `RunState`: status, per-role result, review rounds, error.
- `CoderEvalConfig`: artifact dir, run root, model, tools, iterations, budget, mode.
- `TaskRecord`: id, intent, context, outcome, reference kind, source sessions, split.
- `ReplayResult`: hard/soft, response, fail_reason, optimizer feedback.
- `EditRecord`: target/op/content/anchor/rationale/provenance.
- Console payload: `overview`, `coding`, `workflows`, `evolution`, `evaluation`.

## Error handling

- P1A: typed `RoleAuthFailed`, `RoleRateLimited`, `RoleTimeout`,
  `AgentServerError`; no silent retry/model switch.
- Reviewer: one format-repair attempt; invalid/missing decision fails closed.
- Tester: tamper/freeze verification; external test result wins over prose.
- Budget: `BudgetExceeded`; authorization guard before paid calls.
- Console: 404 unknown API/evidence; 500 JSON on internal error; no write.
- Evidence: whitelisted ids; secret redaction; no path parameter.

## Upstream vs EvoCode boundary

Upstream: OpenHands Canvas/Server/Docker runtime, LiteLLM/Postgres, SkillOpt
reflection/gate/EditRecord/staging.

EvoCode: P1A integration, role workflow, frozen evaluation, SkillStore, trace
adapters, evidence pipeline, V3-P2C experiment, V4 console, acceptance scripts.
