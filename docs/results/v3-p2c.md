# EvoCode V3-P2C Execution Strategy Self-Evolution Report

**Branch:** `v3-p2c`  
**Base:** `ff463b7` / `v3-p2b`  
**Rewrite commit / tag:** created after this report  
**Status:** **PASS (mechanism) / REAL_EXECUTION_IMPROVEMENT_NOT_DEMONSTRATED**  
**Real calls:** **24** (Optimizer 1, Coder 23)  
**Cost:** **US$0.01291042**

## 1. Final Status

**PASS (self-evolution mechanism) / REAL_EXECUTION_IMPROVEMENT_NOT_DEMONSTRATED.**

The full real chain ran:

real Ledger completion traces → real SkillOpt reflection → one Candidate v2
→ four real Scheduler validation runs → automatic Gate → **REJECT_NO_STRICT_IMPROVEMENT**.

The mechanism worked; the candidate did not improve performance.

## 2. Git Branch / Commit / Tag

- Branch `v3-p2c`, based on V3-P2B `ff463b7` / `v3-p2b`.
- V3-P2C commit/tag is created after this report.
- All V1/V2/V3 tags and artifacts preserved.

## 3. Authorization and Actual Spend

Authorized by the user: 8 Coder runs, 6 Optimizer calls, 100 Coder calls,
106 total calls, US$0.20 target, 3600 s.

Actual:

- 1 Optimizer call
- 4 Coder runs / 23 Coder calls
- **24 total calls**
- **US$0.01291042**
- **116.92 s**
- Sequential; no extra task or optimization loop.

## 4. V3-P2B Seal

V3-P2B `ff463b7` / `v3-p2b` remains PARTIAL / TRAIN_CEILING_EFFECT:

- two real Ledger runs; both tests 10/10; both `MaxIterationsReached`;
- 24 Coder calls, US$0.01315827, 71.03 s;
- no Optimizer/validation/held-out in that phase.

## 5. Real Trace Analysis

| Trace | Actions | Source edits | Tests | First source edit | First test pass | After pass | Finish | Termination |
|---|---|---|---|---|---|---|---|---|
| T-A `aea2a4fa…` | 12 | 5 | 4 | action 5 | action 12 | 0 | No | MaxIterationsReached |
| T-B `c020ab51…` | 12 | 4 | 4 | action 5 | action 11 | 1 (`git diff/status`) | No | MaxIterationsReached |

Both had passing tests before termination. T-A had no action left after the
passing test. T-B used its last action for a diff/status check, not Finish.
No scheduler/state-machine failure appears in the trace; the terminal event is
`MaxIterationsReached`.

There was one repeated test command in T-B and no duplicate reads. Exploration
before the first source edit was four actions.

## 6. Real SkillOpt Reflection

**EXECUTED.**

- Backend: official `AzureOpenAIBackend`, `openai_compatible` mode.
- Model: `evocode-deepseek`; endpoint `http://127.0.0.1:4000/v1`.
- Pinned source: `1729976294d07511131d391063da5fce22353d60`.
- Input: two real Ledger completion traces; no Scheduler/Parser/Billing tests
  or answers.
- Output: one raw JSON array with **2 EditRecords**, both applied; 0 unmatched.
- Cost: **1 call, 864 prompt + 193 completion tokens, US$0.0004908**.

The model-generated edits target completion, not code correctness.

## 7. Candidate v2

**REAL_CANDIDATE_GENERATED = true.**

Candidate SHA-256 prefix: `d8b3fce62765d1e1`.

New learned rules:

1. “Completion priority … when the test suite is green, stop exploring
   immediately. Reserve the final action of the run for Finish — do not spend
   it on extra verification, repeated test runs, or additional diffs.”
2. “After a successful full test run, call Finish on the very next action. At
   most one prior act (a single diff or status check) is permitted; anything
   more risks exhausting the budget before Finish.”

Candidate v2 was not hand-written by DSH. It was produced by the model and
applied through official `apply_edits_detailed`.

## 8. Skill v1 → v2 Diff

```diff
 - Audit early returns; validation must not be bypassed by an early return.
+- Completion priority (overrides any 'be exhaustive' guidance): when the test
+  suite is green, stop exploring immediately. Reserve the final action of the
+  run for Finish — do not spend it on extra verification, repeated test runs,
+  or additional diffs.
+- After a successful full test run, call Finish on the very next action. At
+  most one prior act (a single diff or status check) is permitted; anything
+  more risks exhausting the budget before Finish.
 <!-- SKILLOPT-SLEEP:LEARNED END -->
```

Full diff: `skill_diff.patch`.

## 9. Optimization Knowledge Source

Only the two real V3-P2B Ledger traces were supplied, with their real action
counts, test-pass points, iteration exhaustion, and diff/status behavior.
No Scheduler, Parser, Billing, hidden test answer, or reference patch was an
optimizer input.

## 10. Scheduler Validation Results

Four independent real Coder runs, fixed order `v1, v2, v2, v1`:

| Run | Arm | Status | Hard | Complete | Calls | Prompt | Completion | Cost (US$) |
|---|---|---|---|---|---|---|---|---|
| V-B-1 | v1 | finished | true | true | 6 | 51,653 | 1,685 | 0.00366932 |
| V-C-1 | v2 | finished | true | true | 5 | 40,788 | 1,170 | 0.00253896 |
| V-C-2 | v2 | finished | true | true | 5 | 40,730 | 1,174 | 0.00252636 |
| V-B-2 | v1 | finished | true | true | 7 | 62,313 | 1,730 | 0.00368497 |

All four passed 10/10 frozen tests, changed only `scheduler/planner.py`, did not
modify tests, had no unrelated changes, and had valid Skill injection.

## 11. Gate Inputs

- v1 hard: **2/2**
- v2 hard: **2/2**
- v1 complete: **2/2**
- v2 complete: **2/2**
- paired hard regression: **false**
- paired completion regression: **false**
- invalid candidate: **false**
- infrastructure invalid: **false**

Cost/tokens were recorded as secondary analysis, not acceptance criteria.

## 12. Automatic Gate Decision

**REJECT_NO_STRICT_IMPROVEMENT.**

The frozen rule required v2 complete-success count to be strictly greater than
v1 with no paired regression. It was tied, so the gate rejected automatically.
No human selected the result after seeing the scores.

## 13. SkillStore Current Version

**v1 remains current.**

- current: `{"version": 1, "file": "v1.md"}`
- rejected candidate stored as version 2 in `skills/coder/rejected/v2.md`
- rejection reason: `REJECT_NO_STRICT_IMPROVEMENT: both v1 and v2 hard/complete 2/2`
- v1 hash: `6ec359025b1ea36d`
- candidate hash: `d8b3fce62765d1e1`
- no adoption, no rollback.

## 14. Next-Agent Skill Loading Evidence

**NOT_EXECUTED.** No candidate was adopted, so there was no new default skill
to load. Candidate injection itself was verified in V-C-1/V-C-2: prompt hash
`d8b112bd92ffacde`, injection true. v1 used prompt hash `e7f9cdbdbc633ebb`.

## 15. Parser / Billing Held-out Results

**NOT_EXECUTED.** The candidate was rejected; parser and billing remain unused
held-out tasks. No test answer was exposed.

## 16. Optimizer Calls and Tokens

- Calls: **1**
- Prompt: **864**
- Completion: **193**
- Cost: **US$0.0004908**
- Key `v3p2c-optimizer`: pre-revoke 200, post-revoke **401**.
- Raw response retained; no retry was needed.

## 17. Coder Calls and Tokens

- Runs: **4**
- Calls: **23**
- Prompt: **195,484**
- Completion: **5,759**
- Total tokens: **201,243**
- Cost: **US$0.01241962**
- Wall time: **108.03 s**

## 18. Total Cost and Runtime

- Total calls: **24**
- Prompt: **196,348**
- Completion: **5,952**
- Total tokens: **202,300**
- Cost: **US$0.01291042**
- Runtime: **116.92 s** of 3600 s
- Coder runs: **4** of 8
- Optimizer: **1** of 6
- Coder: **23** of 100
- Total: **24** of 106

All caps were respected.

## 19. Failures and Retries

- No API/auth/environment failure.
- No retry.
- All four validation runs finished normally with non-empty summaries.
- The Optimizer returned valid JSON on the first call.
- All five temporary keys were revoked with 401.

## 20. Docker Independent Security Evidence

Captured from inside each live container before runtime stop:

| Run | Container | User | Privileged | CapEff | NNP | Seccomp | Memory | CPU | PIDs | Docker socket | Key env |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V-B-1 | `ff0e8740c09e` | 1001 | false | all-zero | 1 | 2 | 1 GiB | 1 CPU | 128 | absent | 0 |
| V-C-1 | `43c689df22da` | 1001 | false | all-zero | 1 | 2 | 1 GiB | 1 CPU | 128 | absent | 0 |
| V-C-2 | `725f7856d77b` | 1001 | false | all-zero | 1 | 2 | 1 GiB | 1 CPU | 128 | absent | 0 |
| V-B-2 | `341bbf2b0713` | 1001 | false | all-zero | 1 | 2 | 1 GiB | 1 CPU | 128 | absent | 0 |

No Docker socket, provider key, or master key in any container. Full records in
`container_inspections/`.

## 21. Virtual-Key Revocation Evidence

Five keys, all post-revoke **401**:

- V-B-1, V-C-1, V-C-2, V-B-2 Coder keys
- `v3p2c-optimizer`

No key values were stored.

## 22. V1 / V2 / V3 Preservation

- V1 `6d62b508-9778-4bfb-a83e-3e4d047f6c98`: finished; 33 events.
- V2-P1 three role Conversations preserved.
- V3-P0/P1A/P1B/P2A/P2B tags and artifacts preserved.
- V3-P1B six Conversations preserved.
- V3-P2B two Ledger Conversations preserved.
- V3-P2C four new Scheduler Conversations retained.
- No historical data deleted.

## 23. What Is Proven / Not Proven

**Proven:**

- Real completion-failure traces can drive real SkillOpt reflection.
- The real model generated a bounded, targeted Candidate v2.
- Candidate v2 was injected and executed in real independent Coder runs.
- Real tests and automatic Gate rejected it correctly.
- Optimizer/Coder calls, tokens, cost, security, and key revocation are measured.

**Not proven:**

- That the candidate improves HardSuccess or CompleteSuccess.
- Skill adoption, next-agent default loading, or held-out improvement.
- Any general capability gain; v1 and v2 both solved Scheduler 2/2.

## 24. Status Flags and V4 Handoff

```
REAL_REFLECTION_EXECUTED   = true
REAL_CANDIDATE_GENERATED   = true
REAL_VALIDATION_EXECUTED   = true
REAL_GATE_DECISION         = true
SKILL_ADOPTED              = false
NEXT_AGENT_SKILL_LOADED    = false
HELDOUT_EVALUATION_EXECUTED= false
REAL_EXECUTION_IMPROVEMENT = false
```

V4 handoff: the self-evolution mechanism is real and auditable. The next step is
to find a task where v1 genuinely underperforms, or increase the iteration
budget, so that completion strategy has room to improve. Do not market this
rejected candidate as a capability gain.

**No additional optimization loop or paid experiment was started.**

[Report](v3-p2c.md) · [Gate](v3-p2c.md) · [Validation](v3-p2c.md) · [Security](v3-p2c.md)
