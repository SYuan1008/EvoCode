# Reproduction Guide

## Requirements

- WSL2 Ubuntu or Linux
- Python 3.12 (standard library for the console)
- `curl`
- Optional for live runs: OpenHands Agent Server 1.66.0, Docker, LiteLLM
- No provider key is needed for historical replay.

## History-only demo

```bash
cd /path/to/evocode
bash scripts/start_evocode.sh
bash scripts/check_evocode.sh
```

Open `http://127.0.0.1:8010/`.

The console reads the sanitized `apps/evocode_console/snapshot.json`; it never
creates a model key. `check_evocode.sh` exits PASS in history mode and skips the
live stack. Use `--full` to require Canvas/P1A/LiteLLM.

Stop:

```bash
bash scripts/stop_evocode.sh
```

## Signed authorization

```bash
mkdir -p .evocode
openssl rand -hex 32 > .evocode/authorization.key
chmod 600 .evocode/authorization.key

python3 scripts/authorize_run.py \
  --operator "your-name" \
  --scope "V2-P1 single real multi-agent run" \
  --task warehouse-bugfix \
  --model evocode-deepseek \
  --max-calls 30 --max-cost-usd 1.0 --max-seconds 1800 \
  --out artifacts/authorization.json
```

The authorization is signed, expiring, task/model/budget-bound and consumed
once. See `docs/authorization.md`.

## Real multi-agent run (requires owner authorization and live stack)

```bash
python3 scripts/v2_p1_real.py --authorization-file artifacts/authorization.json
```

## V3 runners (historical experiments; live stack + Task fixtures required)

```bash
python3 scripts/v3_p2b_train.py --condition A
python3 scripts/v3_p2c_reflect.py
python3 scripts/v3_p2c_validate.py
```

Each consumes/verifies the signed authorization. They are not part of the
zero-cost history demo.

## Fake Upstream new-task path

Requires the local OpenHands/P1A stack and the Fake Upstream model:

```bash
python3 scripts/v4_p1_fake_task.py
```

Expected: 8/8 tests, key post-revoke 401, 0 real calls.

## Tests

```bash
python3 -m unittest tests.security.test_authorization -v
```

Covers valid, duplicate, expired, task/model/scope mismatch, unsigned/tampered,
concurrent one-winner, and second-stage verification.

## Metric sources

`docs/results/metrics.json` reconciles the 113-call scope:
113 calls / 904,430 tokens / US$0.05086502. Fake Upstream/Mock is excluded.

## Troubleshooting

- Port 8010 busy: `EVOCODE_CONSOLE_PORT=8012 bash scripts/start_evocode.sh`.
- Live stack down: history still loads; `check_evocode.sh` uses history mode.
- Authorization rejected: key missing/wrong, expired, already consumed, task or
  model mismatch, or unsigned file.
- Do not put `.evocode/authorization.key` or `artifacts/` in Git.
