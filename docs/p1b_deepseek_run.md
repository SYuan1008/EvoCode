# V1-P1B-DeepSeek Real Agent Run

Status: **PASS** (2026-12-07)

One real OpenHands agent, one Docker conversation, DeepSeek `deepseek-flash`
through LiteLLM alias `evocode-deepseek`, non-thinking mode.

## Result

| Item | Value |
| - | - |
| Conversation | `6cb797e1-052d-425c-ae11-e2a859bf317b` |
| Execution container | `02f96810c017` (removed after run) |
| Agent modification | `shopcart/pricing.py`: `0 < percent < 100` → `0 <= percent <= 100` |
| Tests | 6 passed / 2 errors → **8/8 OK** |
| Test files changed | no |
| Real API calls | **13** |
| Tokens | 47,723 input / 1,068 output |
| Cost | **$0.00427127** (LiteLLM estimate; configured peak rate) |
| Virtual key | revoked (200) |
| Conversation containers after run | 0 |

## Non-thinking verification

- Fake upstream DeepSeek path received `thinking: {"type": "disabled"}`
  and `tools_count=1`.
- Real response had no `reasoning_content`; final usage `reasoning_tokens=0`.
- Request configured `reasoning_effort: none`, `autotitle: false`.

## Failures handled

1. `TerminalTool`/`FileEditorTool` class names are not registered; the
   registry names are `terminal` and `file_editor`.
2. OpenHands' direct LiteLLM call needed a provider prefix; the working model
   is `openai/evocode-deepseek` through the 4001 proxy.
3. `max_parallel_requests=1` plus automatic title generation caused a 429;
   `autotitle:false` removes the extra startup request.
4. `rpm_limit=2` produced controlled 429s after two calls per minute; the run
   resumed after reset and completed with `finished`.

No model was switched; no test was modified; no reference patch was used.

## Security

- Container: uid 1001, cap-drop ALL, no-new-privileges, 1 GiB / 1 CPU / 128 PIDs,
  no Docker socket.
- DeepSeek provider key and LiteLLM master key: not in container env or
  conversation state.
- Only the short-lived virtual key was present in the conversation state.
- Gateway admin path through 4001 returns 404.

## Artifacts

`artifacts/v1-p1b-deepseek/` contains `report.md`, `agent_trace.json`,
`model_usage.json`, `tests_before.log`, `tests_after.log`, `git_diff.patch`,
`container_inspect.json`, `security_check.json`, and failure traces.

## Caveats

LiteLLM `max_budget` is not a strict hard cost cap (R1 finding). This run stayed
well below the target ($0.0043 vs $1), but the provider-side hard quota remains
the only strict financial control. Docker remains rootful with a writable
rootfs/open egress; this is a reviewed demo repository, not a hostile-code
sandbox.
