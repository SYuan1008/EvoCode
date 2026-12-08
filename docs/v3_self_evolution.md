# EvoCode V3 Self-Evolution (P0)

## Scope

V3-P0 proves the engineering loop for **Coder only**:

```
History Collector -> SkillOpt Optimizer -> Candidate Skill
  -> Validation Gate -> Versioned Skill Store -> Agent Skill Injection
```

It is an offline/mock integration: `REAL_LLM_CALLS = 0`. It does not claim that
a real model became better. That is V3-P1.

## Upstream

Microsoft SkillOpt `v0.2.0`, MIT, commit
`e4ea6a6771e797ef820cdd8bfea64c57e0481065`. EvoCode installs the PyPI package
in the isolated `.runtime/v3-p0/skillopt-venv` and uses `skillopt_sleep`:
`TaskRecord`, `MockBackend`, `run_sleep_cycle`, the held-out gate, staging and
`adopt`. See `artifacts/v3-p0/upstream_audit.md`.

## Components

| Component | File | Responsibility |
| - | - | - |
| History collector | `evocode/evolution/trace_adapter.py` | Read real V1-P1B, V1-P1C-R1 and V2-P1 artifacts; build `TaskRecord`s; preserve source IDs, trace/diff hashes, Conversation IDs; train/val/test split |
| Optimizer adapter | `evocode/evolution/mock_backend.py` | Add EvoCode coding rules to SkillOpt-Sleep `MockBackend.RULE_TEXT`; no optimizer logic |
| Loop | `evocode/evolution/run_evolution.py` | One `run_sleep_cycle`; gate; `adopt`; version publication; rollback and injection evidence |
| Skill store | `evocode/evolution/skill_store.py` | Version ledger and immutable accepted/candidate/rejected snapshots; `current.json`; rollback |
| Injection | `evocode/roles.py` | Coder prompt loads the accepted skill through `current.json` |
| Checks | `tests/v3_p0/run_tests.py` | 15 zero-cost checks |

## Data split

- Train: 4 tasks derived from the three real traces, including a cross-task
  review task from the V2 multi-agent result.
- Validation: `val-shopcart`, `val-warehouse` (mock gate only).
- Test: `test-inventory`, `test-orders`, held out under
  `demo/fixtures/inventory-bugfix` and `demo/fixtures/orders-bugfix`.

No test task is used to edit the skill. The test fixtures are not executed by
the mock gate; they are independent held-out task definitions for V3-P1 and are
verified present/untouched by the checks.

## Skill store

`skills/coder/` contains:

- `baseline.md` - live SkillOpt target, adopted v1 after acceptance;
- `accepted/v0.md` - original baseline snapshot;
- `accepted/v1.md` - accepted candidate (content hash `6ec359025b1ea36d`);
- `candidates/` - generated proposals and metadata;
- `rejected/` - rejected proposals, never promoted;
- `history.json` - version ledger (parent, scores, source/task IDs, hashes,
  timestamps, rejection reasons);
- `current.json` - pointer to the active accepted version.

`rollback()` restores the previous accepted version; rollback test evidence is
in `artifacts/v3-p0/rollback_test.json` (`rollback_ok=true`).

## Gate semantics

The SkillOpt-Sleep held-out gate compares the baseline and the candidate on
validation tasks. In this deterministic mock run: baseline `0.0`, candidate
`1.0`, action `accept_new_best`. The gate is not reimplemented; the V3 code
calls the upstream cycle and records the result. Reject (no improvement) and
reject (harmful/degradation) paths are tested separately.

## Injection

`load_coder_skill()` resolves `skills/coder/current.json`, validates the file,
and `coder_prompt()` inserts a `## Learned Coder Skill` block. The test
confirms `skill_loaded=true`, `skill_in_prompt=true`, accepted version 1, skill
hash `6ec359025b1ea36d`, prompt hash `4f75f930f81ae3b9`.

## Evidence

`artifacts/v3-p0/`: `source_traces.json`, `skill_candidates.json`,
`gate_results.json` (15-check summary), `run_manifest.json` (cycle gate),
`version_history.json`, `rollback_test.json`, `skill_injection_test.json`,
`security_check.json`, `skillopt_state/`, `report.md`, `upstream_audit.md`.

## Limitations

- The score is deterministic mock behavior, not model improvement.
- The sample is small; no statistical claim.
- SkillOpt has no native OpenHands conversation backend; the adapter is the
  only OpenHands-specific layer.
- The held-out fixtures are not executed by the mock gate.

## V3-P1 (not started)

Compare no-skill / baseline-skill / optimized-skill on real DeepSeek runs with
the same model, paired tasks, budget, and tests. Record success/test pass,
calls, tokens, cost, wall time, unrelated edits, and regressions. Require a new
explicit cost authorization; reject or roll back if no improvement.

## Real evolution history through V3-P2B

- **V3-P1B (real A/B/C pilot):** six real DeepSeek Coder runs on cache/csv.
  A/B/C were all 2/2; no C success-rate advantage. 33 billed calls,
  US$0.01123463. This was a real evaluation, not skill improvement.
- **V3-P2A (real backend readiness):** pinned official SkillOpt
  `1729976...` in an isolated venv; verified the official
  `AzureOpenAIBackend` OpenAI-compatible mode against LiteLLM/Fake Upstream;
  created ledger/scheduler/parser/billing tasks; gate/store/injection
  regressions pass. No paid reflection.
- **V3-P2B (first real evolution attempt):** two real Ledger Coder runs,
  T-A No Skill and T-B Skill v1. Both produced source fixes that pass the
  frozen tests, but both hit the 12-iteration limit before a final summary.
  Result: `TRAIN_CEILING_EFFECT`, `REAL_FAILURE_CORPUS_EMPTY`.
  Optimizer reflection, candidate v2, validation and held-out tests were
  **NOT_EXECUTED**. Skill v1 remains current; no new skill was accepted.

The real chain is therefore only partially exercised: real Coder execution and
evidence collection are proven; real failure-driven reflection, candidate
generation, validation gating, adoption and held-out skill effect are not.

To continue, V3-P2C should first raise the agent iteration budget (new
authorization) or use a harder train task where the Coder genuinely fails,
then run official `Backend.reflect` and real validation.

## V3-P2C execution-strategy result (real)

V3-P2B's two Ledger runs both passed the frozen tests but hit
`MaxIterationsReached`. Trace analysis found:

- first source edit at action 5 in both traces;
- first test pass at action 12 (T-A) and action 11 (T-B);
- T-A had no post-pass action; T-B used action 12 for `git diff/status`;
- neither called Finish; no scheduler/state-machine failure was observed.

The real follow-up ran: one official SkillOpt reflection on the two traces →
one model-generated Candidate v2 (completion-priority rules) → four real
Scheduler runs (`v1,v2,v2,v1`) → frozen Gate. All four runs finished with
HardSuccess and CompleteSuccess; v1 and v2 were both 2/2. The automatic Gate
returned `REJECT_NO_STRICT_IMPROVEMENT`; Candidate v2 is stored rejected and
v1 remains current. Optimizer: 1 call / 1,057 tokens / US$0.0004908.
Coder: 23 calls / 201,243 tokens / US$0.01241962. Total 24 calls /
US$0.01291042. Parser/Billing held-out were not executed.

The self-evolution mechanism is now proven end-to-end; execution improvement
is not demonstrated.

