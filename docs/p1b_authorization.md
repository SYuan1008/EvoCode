# V1-P1B Authorization and Readiness

Status: **READY_FOR_AUTHORIZATION** (no real model calls)

## What is ready

- Canvas 8000 is connected to the P1A Docker-runtime backend at 8001.
  Active backend: `P1A Docker Runtime`; `/server_info` reports
  `conversation_runtime=docker`.
- Open Workspace is disabled only because no LLM is configured; this is the
  authorization gate, not a backend failure.
- LiteLLM gateway (virtual keys, PostgreSQL, nginx path filter) is running.
- The disposable fixture is at the `v0-bug` baseline: 6 passed, 2 errors.
- No real provider key is present and no real model has been called.

## What is not guaranteed

`fail_closed_budget_enforcement` is supported and enabled, but tests show:

- sequential budget: `200, 200, 422`, spend `0.604 > 0.4`;
- five concurrent requests with `max_parallel_requests=1`: 1 allowed, 4 rate-limited;
- database stopped: request still returned **200**;
- unpriced model: **200** with `max_budget=0.001`.

```
HARD_CALL_CAP = NOT_VERIFIED
HARD_COST_CAP = NOT_VERIFIED
DB_FAIL_CLOSED = FAILED
UNKNOWN_COST_BYPASS = TRUE
```

A real run needs a provider-side hard quota or explicit acceptance of a bounded
overshoot. The gateway is not a strict financial control.

## Safe authorization method

Do **not** paste a key into chat or a Git file. Create a mode-600 file:

```bash
mkdir -p ~/projects/evocode/.runtime/p1b
cat > ~/projects/evocode/.runtime/p1b/provider.env <<'ENV'
P1B_PROVIDER=openai
P1B_MODEL=<exact-model>
P1B_API_BASE=<optional-base-url>
P1B_API_KEY=<provider-key>
P1B_MAX_BUDGET_USD=1
P1B_MAX_CALLS=20
ENV
chmod 600 ~/projects/evocode/.runtime/p1b/provider.env
```

Then reply **authorized**. The next run will keep the provider key only in
LiteLLM, create a 15-minute virtual key for one model with
`max_parallel_requests=1`, `rpm_limit=2`, and `max_budget=1`, use a one-time
fixture copy, capture the trace/diff/tests, and revoke the key.

Without this file and an explicit **authorized**, `REAL_LLM_CALLS=0`.
