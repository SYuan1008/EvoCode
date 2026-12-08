# V3-P1A Real Skill Evaluation Preflight

V3-P1A prepares, but does not execute, a fair Coder-only A/B/C evaluation:

- **A** no skill
- **B** baseline `skills/coder/accepted/v0.md`
- **C** Mock-Optimized `skills/coder/accepted/v1.md`

The three prompts are frozen and differ only by the explicit skill block. The
runner creates one isolated workspace and one P1A conversation per run, captures
the exact create/run request bodies, checks the run-record user event hash,
restores frozen tests before scoring, and revokes the short-lived key.

## Task design

- Dev regression only: shopcart and warehouse (training roots; not evidence).
- Validation: inventory (rule-transfer) and orders (state machine + rounding).
- Pilot test: `cache-bugfix` and `csv-bugfix`, independent roots.
- Each task records a task hash, test-file hashes, a known initial failure, and
  a verified reference fix (preflight-only; never copied to the agent).

## Zero-cost evidence

- `tests/v3_p1a/run_tests.py` — 19 checks, fake-wire matrix only.
- `artifacts/v3-p1a/` — preflight report, task manifest, conditions, fake matrix,
  P1A Fake-Upstream smoke, security and backend audit.
- No real DeepSeek/provider call; `REAL_LLM_CALLS = 0`.

## Authorization gate

A paid run requires a signed authorization file and
`EVOCODE_V3P1A_ENABLE_REAL=1`. This preflight does not invoke it.

## Future real skill generation

Use SkillOpt's official `codex` CLI backend (configured to the local LiteLLM
gateway) or an approved thin OpenAI-compatible `CliBackend` that implements only
`_call()`. Do not rewrite the optimizer/gate or upgrade the whole dependency
stack without a reason. Generate a candidate, validate on independent tasks,
gate accept/reject, then freeze the held-out test.
