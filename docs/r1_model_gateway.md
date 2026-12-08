# V1-P1A-R1 — LiteLLM Model Gateway and Scoped Tokens

## 1. Purpose

V1-P1A showed that the execution shell can recover the conversation's model
key. R1 keeps a real provider key out of the conversation by inserting a
trusted LiteLLM Proxy and giving the conversation only a short-lived,
model-scoped, budgeted virtual key.

```
real provider (future)  ←  LiteLLM Proxy (master key)  ←  virtual key  ←  OpenHands conversation
                                ↑ PostgreSQL (keys/budgets)
```

This round uses a fake OpenAI-compatible upstream; no real model was called.

## 2. Components and versions

| Component | Version | License | Role |
| - | - | - | - |
| LiteLLM Proxy | 1.112.1 | MIT | OpenAI-compatible gateway, virtual keys, budgets, rate limits |
| Prisma Client Python | 0.15.0 / Prisma CLI 5.17.0 | Apache-2.0 | LiteLLM DB client/schema |
| PostgreSQL | 16.15 | PostgreSQL License | virtual-key, budget, spend store |
| nginx-light | 1.24.0 | BSD-2-Clause | path filter: only `/v1` + `/health` exposed to containers |
| Fake Upstream | this repo | — | fixed OpenAI-compatible test response only |

LiteLLM requires a database for virtual keys. A project-scoped PostgreSQL
cluster is used at `127.0.0.1:55432` with data in `.runtime/r1/pgdata`; no
system service is used.

## 3. Network boundary

- LiteLLM admin + `/v1`: `127.0.0.1:4000` (host only).
- nginx path filter: `172.17.0.1:4001` (Docker bridge gateway); only `/v1/`
  and `/health` are proxied; `/key/*`, `/user/*`, `/model/*` return 404.
- Fake upstream: `127.0.0.1:18080` (not reachable from containers).
- PostgreSQL: `127.0.0.1:55432` (not reachable from containers).
- OpenHands conversation base URL: `http://host.docker.internal:4001/v1`.

The conversation can reach only the path filter; it cannot reach the admin
port, the fake upstream, or the DB.

## 4. Virtual key policy

Conversation keys are created by the master key with:

- `models`: exactly one alias (`fake-model-a` or `fake-model-b`);
- `max_budget`: 0.4 USD (test units);
- `duration`: 10 minutes;
- `rpm_limit`: 2;
- `max_parallel_requests`: 1;
- no admin route.

The master key is stored only in `.runtime/r1/litellm-master` (mode 600, Git
ignored). The fake upstream key is stored only in
`.runtime/r1/fake-upstream-key` (mode 600). Neither is passed to a conversation.

## 5. OpenHands integration

The P1A outer Agent Server at `127.0.0.1:8001` runs with
`OH_CONVERSATION_RUNTIME=docker`. A conversation is created with:

```json
{
  "workspace": {"kind": "LocalWorkspace", "working_dir": "<fixture>"},
  "conversation_runtime": "docker",
  "agent": {"llm": {
    "model": "fake-model-a",
    "api_key": "<virtual key>",
    "base_url": "http://host.docker.internal:4001/v1"
  }},
  "container": {"memory": "1g", "cpus": 1, "browser": false}
}
```

No `/run` or model loop is started.

## 6. Token exposure result

Inside the real execution container, the shell can still recover the
per-conversation virtual key from the encrypted `base_state.json` using
`OH_SECRET_KEY`. That is expected: any secret in the execution domain is
assumable-compromised. The important change is the **scope**:

- the recovered token is a virtual key, not the LiteLLM master key or the
  provider key;
- it can call only its allowed model alias;
- it cannot access admin routes;
- it has a budget, RPM limit, parallel limit, expiry, and can be revoked;
- conversation A and B receive different virtual keys;
- the provider/master secrets are not in the conversation state or env.

## 7. Tested controls

| Control | Result |
| - | - |
| Normal fake call | 200, `FAKE_UPSTREAM_OK` |
| Invalid token | 401 |
| Model allowlist (A→B, B→A) | 403 |
| Virtual key → admin `/key/generate` (4000) | 401 |
| Virtual key → admin path through nginx (4001) | 404 |
| Master key through nginx | 404 |
| Rate limit `rpm_limit=2` | `200,200,429` |
| Token expiry (`duration=5s`) | `200` then `401` |
| Token revocation | delete 200, next call 401 |
| Upstream down | 500, no fallback; recovery 200 |
| Foreign project/Docker socket | not visible |
| Different conversation tokens | distinct hash; cross-model 403 |

## 8. Budget and call-cap limits (important)

LiteLLM `max_budget` is **not a reservation/hard cap**:

- sequential test with `max_budget=0.4`, one call cost ~0.3:
  `200, 200, 422`; the 422 reports `Current cost: 0.604 > 0.4`.
- concurrent test without `max_parallel_requests`: 5/5 calls returned 200.
- with `max_parallel_requests=1`: 1/5 returned 200, 4/5 returned 429.

There is no cumulative call-count limit in LiteLLM. Therefore:

```
HARD_CALL_CAP = NOT_VERIFIED
HARD_COST_CAP = NOT_VERIFIED
```

Rate limits, parallel limits, expiry, and revocation are effective; they are
not a substitute for a hard call/cost cap. For a real run, use a provider-side
hard quota and/or a gateway that reserves budget before dispatch.

## 9. UI connection

The V1-P0 Canvas at `http://127.0.0.1:8000/canvas` is connected to its own
local Agent Server (`conversation_runtime=local`). The P1A Docker-runtime
control service at `127.0.0.1:8001` is API-only and is **not** connected to
that Canvas. Official Canvas remote-backend configuration is the path for
V1-P1B; the frontend was not rewritten.

## 10. Reproduce

```bash
# One-time dependencies
apt-get install -y --no-install-recommends postgresql-16 nginx-light
# (project PostgreSQL cluster is started by start_r1_gateway.sh)
uv venv .runtime/r1/litellm-venv --python /usr/bin/python3
uv pip install --python .runtime/r1/litellm-venv/bin/python \
  'litellm[proxy,extra-proxy]==1.112.1'
# One-time Prisma setup after PostgreSQL is running
scripts/r1_setup_prisma.sh

# Start / check / stop
scripts/start_r1_gateway.sh
scripts/stop_r1_gateway.sh

# Tests
python3 scripts/r1_gateway_tests.py
python3 scripts/r1_create_conversations.py
python3 scripts/r1_shell_probe.py --side a --label first
```

Secrets are created on first start and are mode 600 under `.runtime/r1/`; they
are never committed.

## 11. Strict budget mode audit (V1-P1B)

LiteLLM 1.112.1 contains `budget_reservation.py` and supports
`general_settings.fail_closed_budget_enforcement`. It was enabled and tested:

| Test | Result |
| - | - |
| sequential budget (`max_budget=0.4`) | `200, 200, 422`; spend `0.604 > 0.4` |
| 5 concurrent, `max_parallel_requests=1` | `200, 429, 429, 429, 429` |
| PostgreSQL stopped | request still **200** (not fail-closed) |
| unpriced model, `max_budget=0.001` | **200** (cost not priced) |
| rate limit | `200, 200, 429` |
| expiry | `200 → 401` |

Conclusion: the reservation/strict flag does not make the key budget a hard
cap for this deployment, and DB loss does not default to deny. Use a provider
hard quota and/or a budget-reserving gateway for a real run.
