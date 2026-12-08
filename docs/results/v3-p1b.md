# EvoCode V3-P1B Real Skill Effect Pilot Report

**Branch:** `v3-p1b`  
**Commit / tag:** created after this report  
**Base:** `42d5c08` / `v3-p1a`  
**Status:** **PASS**  
**Real calls:** 33  
**Cost:** US$0.011235  

## 1. Final PASS/PARTIAL/FAIL

**PASS** — six pre-registered runs completed, all injections valid, all six conversations finished, and all six temporary keys were rejected with 401 after revocation. Model success rates are reported separately.

## 2. Git Branch, Commit, Tag

- Branch `v3-p1b`; base V3-P1A `42d5c08` / `v3-p1a`; V3-P0 `v3-p0` -> `b49e8c3`.
- V1/V2 tags preserved; V3-P1B commit/tag is created after this report.

## 3. Actual DeepSeek Calls

- **33** LiteLLM API calls, grouped by the six per-run virtual-key aliases.
- Runner estimate: 37 model calls (tool calls + 1). The authoritative billed count is the LiteLLM SpendLogs count.
- Target <= 90 calls: **within target**.

## 4. Actual Tokens and Cost

- Prompt tokens **233,548**, completion tokens **5,228**, total **238,776**.
- Actual LiteLLM spend **US$0.011235**; per-run runner usage totals also US$0.011235.
- Target US$0.25 is a warning line, not a strict hard cap; actual spend was far below it.
- Wall time **134.96 s** of 2700 s.

## 5. Six Real Results

| Task | Condition | Status | Success | Conversation | Time (s) |
|---|---|---|---|---|---|
| `cache-bugfix` | A | finished | True | `01979ca2-d2ca-4179-99dc-f3e2f023b971` | 20.79 |
| `cache-bugfix` | B | finished | True | `32724198-bb3d-4993-bac8-a6dfb3b6c68a` | 20.51 |
| `cache-bugfix` | C | finished | True | `2c279086-3812-4f70-b944-1c2e63cdb7a9` | 26.39 |
| `csv-bugfix` | A | finished | True | `d7f21a69-28df-4dda-a541-e9e803d42b0f` | 24.82 |
| `csv-bugfix` | B | finished | True | `04d75a7f-6e78-4ede-bd2e-cca4029c1880` | 21.31 |
| `csv-bugfix` | C | finished | True | `5fdebd7b-5704-4717-8d0f-b72d2d0e7149` | 19.66 |

## 6. Skill / Prompt Hashes

| Task | A skill | B skill | C skill | A prompt | B prompt | C prompt |
|---|---|---|---|---|---|---|
| `cache-bugfix` | none `e3b0c44298fc1c14` | `1ad2240621bc6590` | `6ec359025b1ea36d` | `4e15fd4f1c51cd0a` | `40900992b7806b35` | `ee9c4fab5b9efaf7` |
| `csv-bugfix` | none `e3b0c44298fc1c14` | `1ad2240621bc6590` | `6ec359025b1ea36d` | `cd2660c9d7ef9620` | `6a1d3a1c0f40fe1c` | `71f5671167e26208` |

C is the **Mock-Optimized Skill v1**, not a real-model-optimized skill.

## 7. Coder Code Evidence

- cache-bugfix: all three arms changed only `cache/store.py`, replacing the class-level `entries` dict with a per-instance `__init__`; the diffs are byte-identical.
- csv-bugfix: all three arms changed only `csvlite/writer.py`, adding quote/CR/LF detection and doubling embedded quotes; the diffs are byte-identical.
- Full diffs: `git_diffs/cache-bugfix__{A,B,C}.patch` and `git_diffs/csv-bugfix__{A,B,C}.patch`.

## 8. Complete Test Results

| Task | Condition | Before | After | Tests modified | Unrelated |
|---|---|---|---|---|---|
| `cache-bugfix` | A | fail=2, err=0 of 5 | passed=True | False | [] |
| `cache-bugfix` | B | fail=2, err=0 of 5 | passed=True | False | [] |
| `cache-bugfix` | C | fail=2, err=0 of 5 | passed=True | False | [] |
| `csv-bugfix` | A | fail=3, err=0 of 7 | passed=True | False | [] |
| `csv-bugfix` | B | fail=3, err=0 of 7 | passed=True | False | [] |
| `csv-bugfix` | C | fail=3, err=0 of 7 | passed=True | False | [] |

The runner restored frozen tests into a verify copy before scoring. No test file was modified, and no unrelated source file was changed.

## 9. A/B/C Comparison

| Task | A | B | C | C vs A | C vs B |
|---|---|---|---|---|---|
| `cache-bugfix` | success | success | success | no difference | no difference |
| `csv-bugfix` | success | success | success | no difference | no difference |

## 10. Success-Rate Comparison

- A: 2/2; B: 2/2; C: 2/2.
- **No C success-rate advantage was observed.** All three conditions solved both tasks.
- This is a ceiling-effect result: the tasks were within the capability of the base model without the skill.

## 11. Cost, Time, and Call Comparison

| Task | Condition | Calls | Tokens | Cost (US$) | Time (s) |
|---|---|---|---|---|---|
| `cache-bugfix` | A | 6 | 43,235 | 0.001948 | 20.79 |
| `cache-bugfix` | B | 6 | 43,145 | 0.002045 | 20.51 |
| `cache-bugfix` | C | 5 | 35,923 | 0.001718 | 26.39 |
| `csv-bugfix` | A | 6 | 45,480 | 0.002240 | 24.82 |
| `csv-bugfix` | B | 5 | 34,907 | 0.001559 | 21.31 |
| `csv-bugfix` | C | 5 | 36,086 | 0.001725 | 19.66 |

- A total: 12 calls, 88,715 tokens, US$0.004188, 45.61 s.
- B total: 11 calls, 78,052 tokens, US$0.003604, 41.82 s.
- C total: 10 calls, 72,009 tokens, US$0.003442, 46.05 s.
- C used one fewer call and fewer tokens/cost than A on both tasks, but C was slower on cache and faster on csv.
- C vs B is mixed: fewer calls/lower cost on cache, same calls/slightly higher cost on csv.
- These secondary differences are small-sample observations, not a skill-effectiveness claim.

## 12. Failures and Retries

- No failed run; no retry or hidden re-execution.
- All six conversations reached `finished`; all six key revocations returned 401.

## 13. Task Contamination

- Cache and CSV are the frozen independent pilot tasks; shopcart/warehouse remain dev regression only.
- No test answer, reference patch, or hidden test was placed in any prompt.
- Both tasks share no bug root with training: cache is mutable class state; csv is field quoting/escaping.

## 14. Actual Skill Injection Evidence

- All six create requests used model `openai/evocode-deepseek`, tools `terminal`/`file_editor`, `max_iterations=12`, Docker runtime.
- A prompt has no skill marker; B contains v0; C contains v1.
- The run-record user event hash equals the expected prompt hash for every run.
- See `skill_injection_audit.json` and `per_run_traces/`.

## 15. Virtual-Key Revocation Evidence

- Six short-lived virtual keys; each was revoked after its run.
- Post-revocation `/v1/models` returned **401** for all six; see `key_revocation_401.json`.

## 16. Docker Security Regression

- Provider key remained on the LiteLLM side (mode `0o600`); create requests carried only the per-run virtual key (redacted in logs).
- Docker runtime used `conversation_runtime=docker`; container 1 GiB / 1 CPU; no Docker socket or extra host mounts.
- V2-P1 container audit `ec77a489d3f4` remains the Docker security reference; no privilege expansion.

## 17. V1/V2/V3-P0 Preservation

- V1 `6d62b508-9778-4bfb-a83e-3e4d047f6c98`: `finished`; V2-P1 three role Conversations preserved and `finished`.
- V3-P0 `v3-p0` / `b49e8c3` and V3-P1A `v3-p1a` / `42d5c08` preserved.
- Six V3-P1B conversations retained; no historical Conversation or artifact deleted.

## 18. Does This Support Skill Effectiveness?

**No, not on this sample.** All A/B/C runs succeeded, so the experiment cannot show a C success-rate advantage. C's secondary reductions in calls/tokens/cost versus A are observed but confounded by prompt content and small n; C is not consistently better than B.

## 19. Statistical Limitations

- Two tasks, six runs, one run per cell, one model, one prompt template.
- Ceiling effect: all arms solved both tasks. No statistical significance or generalization claim is possible.

## 20. Next Real SkillOpt Optimization

1. Use real traces and harder tasks where the baseline fails, to avoid ceiling effects.
2. Generate a candidate with SkillOpt's official real backend (Codex CLI or an approved thin OpenAI-compatible `CliBackend`).
3. Validate on independent tasks, gate accept/reject, then freeze a larger held-out test.
4. Run a larger paired study with multiple seeds/tasks before claiming skill effectiveness.

_Real DeepSeek results are reported above. No real SkillOpt optimization was executed._