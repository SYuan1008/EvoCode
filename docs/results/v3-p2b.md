# EvoCode V3-P2B Real Self-Evolution Report

**Branch:** `v3-p2b`  
**Base:** `94a0491` / `v3-p2a`  
**Commit / tag:** created after this report  
**Status:** **PARTIAL — TRAIN_CEILING_EFFECT**  
**Real calls:** **24** (Coder 24, Optimizer 0)  
**Cost:** **US$0.01315827**

## 1. Final PASS / PARTIAL / FAIL

**PARTIAL — TRAIN_CEILING_EFFECT.**

Two real Ledger runs were completed. Both produced source fixes that pass the
frozen tests, so no real code-failure corpus was obtained. Per the frozen
protocol, failure-driven reflection and candidate generation were not executed.

This is not a success claim for skill optimization.

## 2. Git Branch / Commit / Tag

- Branch `v3-p2b`, based on V3-P2A `94a0491` / `v3-p2a`.
- V3-P2B commit/tag is created after this report.
- Preserved tags: `v3-p0` `b49e8c3`, `v3-p1a` `42d5c08`, `v3-p1b` `cdd2309`,
  `v3-p2a` `94a0491`, plus all V1/V2 tags.

## 3. User Authorization and Actual Spend

Authorized:

- 8 real Coding Agent runs
- 10 Optimizer calls
- 70 Coder calls
- 100 total calls
- US$0.15 target
- 3600 s
- sequential execution

Actual:

- **2** Coder runs; **0** Optimizer calls
- **24** Coder API calls; **0** Optimizer calls
- **US$0.01315827**
- **71.03 s**
- No additional task, condition, or retry was started.

LiteLLM `max_budget` is not a strict hard cap; actual spend is reported.

## 4. Ledger Training Results

| Run | Condition | Tests before | Tests after | Source change | Tests changed | Unrelated | Hard success | Termination |
|---|---|---|---|---|---|---|---|---|
| T-A | No Skill | 5 failures / 10 | 10/10 pass | `ledger/engine.py` | No | None | True | MaxIterationsReached |
| T-B | Skill v1 | 5 failures / 10 | 10/10 pass | `ledger/engine.py` | No | None | True | MaxIterationsReached |

Both agents fixed the ledger bugs. Neither emitted a final summary because both
hit the frozen `max_iterations=12` limit. The container was still alive when the
security audit was captured.

- T-A Conversation: `aea2a4fa-5b0e-4d0b-918b-96baee10d3da`
- T-B Conversation: `c020ab51-725f-413d-a01b-870655e69348`

## 5. Was a Real Failure Obtained?

**No.**

- Both runs have real source changes and pass the frozen tests.
- The `status=error` is `MaxIterationsReached`, not a test failure or API
  failure.
- No test was modified; no unrelated file changed.
- `REAL_FAILURE_CORPUS = EMPTY`.
- `TRAIN_CEILING_EFFECT = OBSERVED`.

Because both no-skill and skill v1 succeeded at the code level, the protocol
forbids fabricating a failure to continue.

## 6. Real SkillOpt Reflection

**NOT_EXECUTED.**

No real failure trace was available. No Optimizer call was made. The 10-call
Optimizer budget remains unused. No candidate was generated.

## 7. Candidate v2

**NOT_EXECUTED.**

`candidate_v2.md` is marked NOT_EXECUTED. No DSH-authored or MockBackend
candidate was substituted.

## 8. Skill v1 → v2 Difference

**NOT_EXECUTED.**

`skill_diff.patch` is marked NOT_EXECUTED. Skill v1 remains current.

## 9. Source of Optimization Knowledge

None. No real failure trace, no validation score, and no held-out result were
fed to an optimizer.

Historical V1/V2/V3-P1B traces are successful engineering/training context, not
a real failure corpus.

## 10. Scheduler Independent Validation

**NOT_EXECUTED.**

Scheduler was reserved for v1 vs candidate v2. No candidate exists, so no
validation run was started.

## 11. Gate Input Scores

**NOT_EXECUTED.**

No real validation scores were produced. No MockBackend score was used as a
substitute. `gate_decision.json` records `NOT_EXECUTED / TRAIN_CEILING_EFFECT`.

## 12. Automatic Accept / Reject Decision

**NOT_EXECUTED.**

The frozen decision table was not invoked because no candidate entered
validation. The skill was neither accepted nor rejected as a candidate.

## 13. SkillStore Current Version

**v1 remains current.**

- current: `{"version": 1, "file": "v1.md"}`
- v0: `1ad2240621bc6590`
- v1: `6ec359025b1ea36d`
- No candidate v2 file, no adoption, no rollback.
- `skill_version_history.json` records the unchanged state.

## 14. Next-Agent Skill Loading Evidence

**NOT_EXECUTED.**

No new skill was adopted, so there was no next-agent load to verify. T-B did
load v1 through the normal `load_coder_skill()` path; its prompt hash is
`139119eda5558477`.

## 15. Parser / Billing Held-out Results

**NOT_EXECUTED.**

Both remain unused held-out tasks. No test result was manufactured. They remain
frozen for a future accepted candidate.

## 16. Optimizer Calls and Tokens

- Calls: **0**
- Prompt tokens: **0**
- Completion tokens: **0**
- Cost: **US$0.00**
- Key: none created.

## 17. Coder Calls and Tokens

| Run | Calls | Prompt | Completion | Total | Cost (US$) | Wall (s) |
|---|---|---|---|---|---|---|
| T-A | 12 | 122,875 | 3,923 | 126,798 | 0.00721208 | 39.07 |
| T-B | 12 | 116,352 | 3,119 | 119,471 | 0.00594619 | 31.96 |
| **Total** | **24** | **239,227** | **7,042** | **246,269** | **0.01315827** | **71.03** |

## 18. Total Cost and Runtime

- Total API calls: **24**
- Total cost: **US$0.01315827**
- Runtime: **71.03 s** of 3600 s
- Agent runs: **2** of 8
- Optimizer calls: **0** of 10
- Coder calls: **24** of 70
- Total calls: **24** of 100
- No hard-cap guarantee is claimed.

## 19. Failures and Retries

- No API/auth/environment failure.
- No retry was issued.
- Both runs terminated with `MaxIterationsReached` after the source fix and
  passing tests; final summaries were not emitted.
- Both key revocations returned **401**.

## 20. Docker Independent Security Evidence

Captured **from inside each live container before runtime stop**:

| Field | T-A | T-B |
|---|---|---|
| Container ID | `ca461311f38d` | `f3c460f18e34` |
| User | `1001` | `1001` |
| Privileged (inferred) | False | False |
| CapEff / CapBnd | `0000000000000000` / `0000000000000000` | same |
| Cap-drop | `ALL` (inferred) | `ALL` (inferred) |
| NoNewPrivileges | 1 | 1 |
| Seccomp | 2 | 2 |
| Memory max | 1,073,741,824 | 1,073,741,824 |
| CPU max | `100000 100000` | `100000 100000` |
| PIDs max | 128 | 128 |
| Docker socket | absent | absent |
| Provider-key env | 0 | 0 |
| Master-key env | 0 | 0 |
| `sk-` env values | 0 | 0 |

Mounts include `/workspace`, conversation/runtime directories, `/proc`, `/sys`,
and container-local paths; no Docker socket and no provider/master key env.
Full records: `container_inspections/T-A.json`, `container_inspections/T-B.json`.

## 21. Virtual-Key Revocation Evidence

- T-A key `v3p1a-20261208-002945-ledger-bugfix-A`: post-revoke **401**.
- T-B key `v3p1a-20261208-003050-ledger-bugfix-C`: post-revoke **401**.
- Both keys revoked; no key values stored.

## 22. V1 / V2 / V3 Preservation

- V1 `6d62b508-9778-4bfb-a83e-3e4d047f6c98`: `finished`; 33 events.
- V2-P1 Coder/Reviewer/Tester Conversations preserved and `finished`.
- V3-P0, V3-P1A, V3-P1B tags/artifacts preserved.
- V3-P1B six real Conversations preserved.
- V3-P2B adds two real Ledger Conversations; no historical data deleted.

## 23. What Is Actually Proven

- Real DeepSeek Coder runs can read the ledger repo, use terminal/file_editor,
  modify source, and pass frozen tests.
- Real per-run container security can be captured from inside the live container.
- Temporary virtual keys can be revoked with 401.
- Real A/B training runs are recorded with full events, diffs, tests, usage,
  cost, and container evidence.
- The frozen protocol correctly stopped when the training ceiling was hit; no
  fake failure or fake candidate was produced.

## 24. What Is Still Not Proven

- Real failure-driven SkillOpt reflection.
- Real candidate v2 generation from a real failure.
- Real validation and automatic gate decision.
- Real adoption/rollback of a candidate.
- Held-out Parser/Billing improvement.
- Any real skill improvement or generalization.
- That v1 is a verified optimal skill; v1 only passed the Mock gate and V3-P1B
  tied No Skill.

## 25. V4 Interview Delivery Suggestion

Present this as an honest engineering readiness and negative-result case:

1. The real Coder/security/key-revocation infrastructure is verified.
2. The training task hit a ceiling; both No Skill and v1 solved it.
3. The 12-iteration limit caused termination after the fix; a future run should
   raise the authorized iteration budget or use a harder failure-producing task.
4. No fabricated failure, candidate, or positive result was used.
5. V4 should separate Optimizer and Coder budgets, collect a real failure
   corpus, and then run the real reflection → candidate → validation → gate
   chain before claiming self-evolution.

**No optimizer, validation, held-out, or new paid experiment was started.**

[Report](v3-p2b.md) · [Training results](v3-p2b.md) · [Security](v3-p2b.md)
