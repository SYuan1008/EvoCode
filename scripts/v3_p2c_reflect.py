#!/usr/bin/env python3
"""V3-P2C real SkillOpt reflection on Ledger completion failures."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts/v3-p2c"
LITELLM = "http://127.0.0.1:4000"
sys.path.insert(0, str(ROOT))

from evocode.authorization import AuthorizationError, consume  # noqa: E402
from evocode.p1a import LiteLLMKeys  # noqa: E402
from skillopt_sleep.backend import AzureOpenAIBackend  # noqa: E402
from skillopt_sleep.memory import apply_edits_detailed  # noqa: E402
from skillopt_sleep.staging import redact_secrets  # noqa: E402
from skillopt_sleep.types import ReplayResult, TaskRecord  # noqa: E402


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def alias_spend(alias: str) -> dict:
    sql = (
        "select count(*), coalesce(sum(spend),0), coalesce(sum(prompt_tokens),0), "
        "coalesce(sum(completion_tokens),0) from \"LiteLLM_SpendLogs\" "
        f"where metadata->>'user_api_key_alias' = '{alias}';"
    )
    out = subprocess.check_output(
        ["psql", "-h", "127.0.0.1", "-p", "55432", "-U", "litellm", "-d", "litellm", "-Atc", sql],
        text=True, timeout=15,
    ).strip()
    calls, cost, prompt, completion = out.split("|")
    return {"calls": int(calls), "cost_usd": round(float(cost), 8),
            "prompt_tokens": int(prompt), "completion_tokens": int(completion)}


def main() -> int:
    try:
        auth = consume(
            ART / "authorization.json",
            expected_task="scheduler-bugfix",
            expected_model="evocode-deepseek",
            expected_scope="V3-P2C execution-strategy self-evolution",
            state_path=ROOT / ".runtime/authorization-consumed.json",
            consumer_id="v3-p2c-reflect",
        )
    except AuthorizationError as exc:
        raise SystemExit(f"AUTHORIZATION_NOT_GRANTED: {exc}") from exc
    trace = json.loads((ART / "trace_analysis.json").read_text())
    runs = {r["label"]: r for r in trace["runs"]}
    skill = (ROOT / "skills/coder/baseline.md").read_text(encoding="utf-8")
    task_text = (ROOT / "demo/fixtures/ledger-bugfix/TASK.md").read_text(encoding="utf-8")
    tasks = []
    failures = []
    for label in ("T-A", "T-B"):
        r = runs[label]
        first_pass = r["first_test_pass_index"]
        after = r["actions_after_first_pass"]
        intent = (
            f"Ledger run {label}: frozen tests pass at action {first_pass}/{r['action_count']} "
            f"but MaxIterationsReached; no Finish. Improve completion strategy."
        )
        task = TaskRecord(
            id=f"v3p2c-{label}-completion",
            project=str(ROOT),
            intent=intent,
            context_excerpt=(
                f"Real Ledger trace {r['conversation_id']}; tests 5/10 fail before, 10/10 pass "
                f"before termination; first source edit action {r['first_source_edit']['index']}; "
                f"actions after first pass: {after}; Finish called: {r['finish_called']}."
            ),
            outcome="fail",
            reference_kind="none",
            tags=["v3-p2c", "execution-strategy", "completion", "ledger"],
            source_sessions=[r["conversation_id"]],
            split="train",
            origin="real",
        )
        response = (
            f"Tests pass 10/10 at action {first_pass}; no code failure; "
            f"actions after pass {after}; Finish called {r['finish_called']}; "
            "MaxIterationsReached before a final summary."
        )
        feedback = (
            "The code is already correct and the frozen tests pass. The failure is completion: "
            "the agent consumed the 12-action budget without calling Finish. Preserve the last "
            "action for Finish once tests are green; do not keep exploring or repeat tests. "
            "A single necessary diff/status check may precede Finish, but not extra verification."
        )
        replay = ReplayResult(
            id=f"v3p2c-{label}-completion",
            hard=0.0,
            soft=0.0,
            response=response,
            fail_reason=f"MaxIterationsReached after tests passed at action {first_pass}; no Finish",
            optimizer_feedback=feedback,
            task_type="coding",
            tools_called=["terminal", "file_editor"],
        )
        tasks.append(task)
        failures.append((task, replay))

    alias = "v3p2c-optimizer"
    keys = LiteLLMKeys(LITELLM, (ROOT / ".runtime/r1/litellm-master").read_text().strip())
    key = keys.create(alias, "evocode-deepseek", duration="20m", rpm=10,
                      max_parallel=1, max_budget=0.05)
    os.environ["AZURE_OPENAI_AUTH_MODE"] = "openai_compatible"
    os.environ["AZURE_OPENAI_ENDPOINT"] = LITELLM + "/v1"
    os.environ["AZURE_OPENAI_API_KEY"] = key
    os.environ["SKILLOPT_SLEEP_COMPAT_MAX_TOKENS"] = "4096"
    os.environ["SKILLOPT_SLEEP_CHAT_EXTRA_BODY"] = '{"thinking":{"type":"disabled"}}'
    started = time.time()
    try:
        backend = AzureOpenAIBackend(deployment="evocode-deepseek", endpoint=LITELLM + "/v1")
        edits = backend.reflect(
            failures=failures,
            successes=[],
            skill=skill,
            memory="",
            edit_budget=3,
            evolve_skill=True,
            evolve_memory=False,
        )
        raw = getattr(backend, "last_reflect_raw", "") or ""
        last_error = getattr(backend, "last_call_error", "") or ""
        tokens_used = backend.tokens_used()
    finally:
        time.sleep(5)
        actual = alias_spend(alias)
        pre = keys.check(key)
        keys.revoke(key)
        post = keys.check(key)
        os.environ.pop("AZURE_OPENAI_API_KEY", None)
    applied, unmatched = [], []
    candidate = ""
    if edits:
        candidate, applied, unmatched = apply_edits_detailed(skill, edits)
    candidate_ok = bool(candidate and candidate != skill and edits)
    forbidden = [x for x in ("scheduler-bugfix", "parser-bugfix", "billing-bugfix",
                             "test_config.py", "test_invoice.py") if x in candidate]
    candidate_ok = candidate_ok and not forbidden
    diff = "".join(difflib.unified_diff(
        skill.splitlines(keepends=True), candidate.splitlines(keepends=True),
        fromfile="skills/coder/baseline.md", tofile="artifacts/v3-p2c/candidate_v2.md",
    ))
    trace_payload = {
        "schema": "v3-p2c-optimizer-trace-v1",
        "status": "EXECUTED" if candidate_ok else ("NO_VALID_EDIT" if not edits else "CANDIDATE_INVALID"),
        "backend": "AzureOpenAIBackend",
        "auth_mode": "openai_compatible",
        "model": "evocode-deepseek",
        "endpoint": LITELLM + "/v1",
        "source_commit": "1729976294d07511131d391063da5fce22353d60",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": round(time.time() - started, 2),
        "input_hashes": {
            "skill_sha256": sha(skill),
            "trace_analysis_sha256": sha((ART / "trace_analysis.json").read_text()),
            "task_text_sha256": sha(task_text),
            "task_ids": [t.id for t, _ in failures],
            "source_sessions": [s for t, _ in failures for s in t.source_sessions],
        },
        "raw_reflect_reply": redact_secrets(raw),
        "last_call_error": last_error,
        "edits": [e.__dict__ for e in edits],
        "applied_edits": [e.__dict__ for e in applied],
        "unmatched_edits": [e.__dict__ for e in unmatched],
        "candidate_sha256": sha(candidate) if candidate else "",
        "candidate_ok": candidate_ok,
        "forbidden_hits": forbidden,
        "optimizer_key_alias": alias,
        "pre_revoke_models_http": pre,
        "post_revoke_models_http": post,
        "billing": actual,
        "backend_tokens_used": tokens_used,
    }
    (ART / "optimizer_trace.json").write_text(json.dumps(trace_payload, indent=2), encoding="utf-8")
    (ART / "optimizer_usage.json").write_text(json.dumps({
        "schema": "v3-p2c-optimizer-usage-v1",
        "status": "EXECUTED" if candidate_ok else "NO_VALID_EDIT",
        "calls": actual["calls"], "cost_usd": actual["cost_usd"],
        "prompt_tokens": actual["prompt_tokens"], "completion_tokens": actual["completion_tokens"],
        "key_revoked": post == 401, "post_revoke_http": post,
    }, indent=2), encoding="utf-8")
    if candidate_ok:
        (ART / "candidate_v2.md").write_text(candidate, encoding="utf-8")
        (ART / "skill_diff.patch").write_text(diff, encoding="utf-8")
    else:
        (ART / "candidate_v2.md").write_text("NO_VALID_CANDIDATE\n", encoding="utf-8")
        (ART / "skill_diff.patch").write_text("NO_VALID_CANDIDATE\n", encoding="utf-8")
    print(json.dumps({
        "status": trace_payload["status"], "edits": len(edits), "applied": len(applied),
        "unmatched": len(unmatched), "candidate_ok": candidate_ok,
        "billing": actual, "key_post": post, "wall": trace_payload["wall_seconds"],
    }, indent=2))
    return 0 if candidate_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
