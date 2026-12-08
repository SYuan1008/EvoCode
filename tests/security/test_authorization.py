"""Offline tests for signed, expiring, one-shot authorizations."""
from __future__ import annotations

import concurrent.futures
import json
import secrets
import tempfile
import unittest
from pathlib import Path

from evocode.authorization import AuthorizationError, consume, issue, validate, verify_consumed

SCOPE = "V2-P1 single real multi-agent run"
TASK = "warehouse-bugfix"
MODEL = "evocode-deepseek"


def _worker(args):
    path, state, key, consumer = args
    try:
        consume(path, expected_task=TASK, expected_model=MODEL, expected_scope=SCOPE,
                state_path=state, consumer_id=consumer, key=key)
        return "ok"
    except AuthorizationError as exc:
        return "rejected:" + str(exc)


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.key = secrets.token_hex(32)
        self.auth = self.dir / "authorization.json"
        self.state = self.dir / "consumed.json"
        self.payload = issue(
            self.auth, operator="test", scope=SCOPE, task=TASK, model=MODEL,
            max_calls=10, max_cost_usd=1.0, max_seconds=600,
            ttl_seconds=600, key=self.key,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_authorization_consumes_once(self):
        got = consume(self.auth, expected_task=TASK, expected_model=MODEL, expected_scope=SCOPE,
                      state_path=self.state, consumer_id="test", key=self.key)
        self.assertEqual(got["nonce"], self.payload["nonce"])
        self.assertTrue(self.state.exists())

    def test_duplicate_consumption_rejected(self):
        consume(self.auth, expected_task=TASK, expected_model=MODEL, expected_scope=SCOPE,
                state_path=self.state, consumer_id="test", key=self.key)
        with self.assertRaises(AuthorizationError):
            consume(self.auth, expected_task=TASK, expected_model=MODEL, expected_scope=SCOPE,
                    state_path=self.state, consumer_id="duplicate", key=self.key)

    def test_expired_rejected(self):
        expired = self.dir / "expired.json"
        issue(expired, operator="test", scope=SCOPE, task=TASK, model=MODEL,
              max_calls=1, max_cost_usd=0.01, max_seconds=1, ttl_seconds=-1, key=self.key)
        with self.assertRaises(AuthorizationError):
            validate(expired, expected_task=TASK, expected_model=MODEL, expected_scope=SCOPE, key=self.key)

    def test_task_model_scope_mismatch_rejected(self):
        for kwargs in (
            {"expected_task": "other-task", "expected_model": MODEL, "expected_scope": SCOPE},
            {"expected_task": TASK, "expected_model": "other-model", "expected_scope": SCOPE},
            {"expected_task": TASK, "expected_model": MODEL, "expected_scope": "other-scope"},
        ):
            with self.assertRaises(AuthorizationError):
                validate(self.auth, key=self.key, **kwargs)

    def test_authorized_true_alone_is_insufficient(self):
        forged = self.dir / "forged.json"
        body = dict(self.payload)
        body["signature"] = "0" * 64
        forged.write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaises(AuthorizationError):
            validate(forged, expected_task=TASK, expected_model=MODEL, expected_scope=SCOPE, key=self.key)

    def test_tampered_nonce_is_rejected(self):
        body = json.loads(self.auth.read_text(encoding="utf-8"))
        body["nonce"] = "f" * 48
        self.auth.write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaises(AuthorizationError):
            validate(self.auth, expected_task=TASK, expected_model=MODEL, expected_scope=SCOPE, key=self.key)

    def test_concurrent_consumption_one_winner(self):
        args = [(self.auth, self.state, self.key, f"worker-{i}") for i in range(2)]
        with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(_worker, args))
        self.assertEqual(sum(1 for r in results if r == "ok"), 1, results)
        self.assertEqual(sum(1 for r in results if r.startswith("rejected:")), 1, results)

    def test_second_stage_verify_accepts_consumed(self):
        consume(self.auth, expected_task=TASK, expected_model=MODEL, expected_scope=SCOPE,
                state_path=self.state, consumer_id="reflect", key=self.key)
        got = verify_consumed(self.auth, expected_task=TASK, expected_model=MODEL, expected_scope=SCOPE,
                              state_path=self.state, key=self.key)
        self.assertEqual(got["task"], TASK)


if __name__ == "__main__":
    unittest.main()
