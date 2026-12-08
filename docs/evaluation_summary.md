# EvoCode Evaluation Summary (V4-P0)

All figures below come from saved artifacts, not from a new model run.
V4-P0 itself made **0** paid model calls.

## Real experiments

| Experiment | Task | Conditions | Hard success | Complete success | Calls | Tokens | Cost (US$) |
|---|---|---|---|---|---:|---:|---:|
| V1-P1C-R1 | percent-discount | single agent | 8/8 tests | finished | 11 | 61,828 | 0.0042934 |
| V2-P1 | warehouse-discount | Coder → Reviewer → Tester | APPROVE; 8/8 | finished | 21 | 155,257 | 0.0092683 |
| V3-P1B | cache + csv | A none / B v0 / C v1 | 2/2 each | finished | 33 | 238,776 | 0.01123463 |
| V3-P2B | ledger-bugfix | T-A none / T-B v1 | 2/2 code | **0/2** normal | 24 | 246,269 | 0.01315827 |
| V3-P2C | scheduler-bugfix | v1 ×2 / v2 ×2 | 2/2 each | 2/2 each | 23 Coder + 1 Optimizer | 202,300 | 0.01291042 |

Real total: **113 calls**, **904,430 tokens**, **US$0.05086502**.

## V3-P2C detail

| Arm | Calls | Prompt | Completion | Total tokens | Cost (US$) |
|---|---:|---:|---:|---:|---:|
| v1 | 13 | 113,966 | 3,415 | 117,381 | 0.00735429 |
| v2 | 10 | 81,518 | 2,344 | 83,862 | 0.00506532 |
| change | -23.1% | — | — | -28.6% | -31.1% |


Both arms had **2/2 HardSuccess** and **2/2 CompleteSuccess**. The frozen Gate
therefore returned **REJECT_NO_STRICT_IMPROVEMENT**. The apparent efficiency
gain is a small-sample secondary observation, not a proven generalization.

## V3-P1B / V3-P2B findings

- **V3-P1B**: no correctness difference between A (no skill), B (v0), and C
  (v1). All 2/2. No evidence that the Mock-adopted v1 improved success.
- **V3-P2B**: both Ledger runs fixed the code and passed 10/10 tests, but both
  ended at `MaxIterationsReached` before a final summary. Code success 2/2,
  normal completion 0/2. No real code-failure corpus was produced.
- **V3-P2C**: trace analysis found the first test pass at action 12 (T-A) and
  action 11 (T-B); no post-pass redundant test. T-B used its last action for
  `git diff/status`, not Finish. The real candidate targeted completion, but
  v1 already completed 2/2 on Scheduler.

## Fake Upstream / Mock

| Artifact | Calls | Cost | Meaning |
|---|---:|---:|---|
| V2-P0 rework | 0 | 0 | Fake Upstream engineering validation |
| V3-P0 accept/rollback | 0 | 0 | MockBackend gate/store verification |
| V3-P2A backend probe | 0 | 0 | official backend against fake endpoint |

These are not capability results and are labeled MOCK in the console.

## What may and may not be claimed

May claim:

- real single-agent and multi-agent runs with real tests;
- real trace capture, cost accounting and key revocation;
- real self-evolution mechanism: reflection, candidate, validation, gate reject.

May not claim:

- v1 is a verified optimal skill;
- multi-agent is better than single-agent from cross-task numbers;
- v2 improved capability or completion;
- statistical significance or broad generalization.

Do not compare V1 and V2 scores across different tasks as a multi-agent gain.
