# Authorization

## Why signed, expiring, one-shot?

A historical `authorization.json` with `authorized: true` must not be reusable.
The release uses a local HMAC key, a nonce, an expiry, task/model/scope binding,
positive caps, and an atomic consumed-state file.

`authorized: true` alone is **not** sufficient. A tampered or unsigned file is
rejected.

## Key setup

The key stays outside Git (`.gitignore` includes `.evocode/` and `.runtime/`):

```bash
mkdir -p .evocode
openssl rand -hex 32 > .evocode/authorization.key
chmod 600 .evocode/authorization.key
```

Alternatively set `EVOCODE_AUTH_KEY` to a hex/base64 key. `EVOCODE_AUTH_KEY_FILE`
can point to another 0600 file. Never commit the key.

## Issue an authorization

```bash
python3 scripts/authorize_run.py \
  --operator "your-name" \
  --scope "V2-P1 single real multi-agent run" \
  --task warehouse-bugfix \
  --model evocode-deepseek \
  --max-calls 30 --max-cost-usd 1.0 --max-seconds 1800 \
  --ttl-seconds 900 \
  --out artifacts/authorization.json
```

Fields:

| Field | Meaning |
|---|---|
| `nonce` | unique random id; consumed once |
| `scope` | exact workflow scope |
| `task` | exact fixture/task id |
| `model` | exact LiteLLM alias |
| `max_calls` / `max_cost_usd` / `max_seconds` | positive caps |
| `issued_at` / `expires_at` | UTC validity window |
| `signature` | HMAC-SHA256 over canonical fields |

## Consumption

`evocode/authorization.py`:

- `validate()` — signature, schema, expiry, task/model/scope, caps.
- `consume()` — exclusive `fcntl` lock, atomic state append, one success.
- `verify_consumed()` — second stage of one pipeline (e.g. V3-P2C reflect then
  validate) verifies the same nonce was consumed; it does not grant a new run.

State default: `.runtime/authorization-consumed.json` (ignored).

## Runners

- `scripts/v2_p1_real.py` — consumes `warehouse-bugfix` / `evocode-deepseek` /
  V2-P1 scope.
- `scripts/v3_p2b_train.py` — consumes `ledger-bugfix` / V3-P2B scope.
- `scripts/v3_p2c_reflect.py` — consumes `scheduler-bugfix` / V3-P2C scope.
- `scripts/v3_p2c_validate.py` — verifies the consumed authorization.

Old historical files from the development repo are excluded from this release;
if copied in, they have no valid signature and are rejected.

## Offline tests

```bash
python3 -m unittest tests.security.test_authorization -v
```

Covers: valid consume, duplicate rejection, expiry, task/model/scope mismatch,
tampered/unsigned file, concurrent one-winner, and second-stage verify.

## Limits

This is a local process guard, not a remote identity system or provider hard
budget. The HMAC key and consumed state are trusted-local. LiteLLM `max_budget`
remains soft unless provider-side quota is configured.
