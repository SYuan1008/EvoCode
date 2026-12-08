#!/usr/bin/env python3
"""Issue a signed, expiring, task-bound authorization for a paid run.

Key setup (never commit the key):
  mkdir -p .evocode
  openssl rand -hex 32 > .evocode/authorization.key
  chmod 600 .evocode/authorization.key
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evocode.authorization import AuthorizationError, issue, load_key  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "artifacts/authorization.json")
    ap.add_argument("--operator", required=True)
    ap.add_argument("--scope", required=True)
    ap.add_argument("--task", required=True)
    ap.add_argument("--model", default="evocode-deepseek")
    ap.add_argument("--max-calls", type=int, required=True)
    ap.add_argument("--max-cost-usd", type=float, required=True)
    ap.add_argument("--max-seconds", type=int, required=True)
    ap.add_argument("--ttl-seconds", type=int, default=1800)
    ap.add_argument("--key-file", type=Path, default=None)
    args = ap.parse_args()
    try:
        key = load_key(key_file=args.key_file)
        payload = issue(
            args.out, operator=args.operator, scope=args.scope, task=args.task,
            model=args.model, max_calls=args.max_calls, max_cost_usd=args.max_cost_usd,
            max_seconds=args.max_seconds, ttl_seconds=args.ttl_seconds, key=key,
        )
    except AuthorizationError as exc:
        print(f"AUTHORIZATION_ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"path": str(args.out), "nonce": payload["nonce"],
                      "task": payload["task"], "model": payload["model"],
                      "expires_at": payload["expires_at"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
