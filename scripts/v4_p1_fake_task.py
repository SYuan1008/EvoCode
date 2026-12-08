#!/usr/bin/env python3
"""V4-P1 zero-cost new-task path: real P1A/Docker + Fake Upstream model."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts/v4-p1"
FIXTURE = ROOT / "demo/fixtures/warehouse-bugfix"
P1A = "http://127.0.0.1:8001"
sys.path.insert(0, str(ROOT))

from evocode.evaluation.coder_eval import _changed_files, _init_repo  # noqa: E402
from evocode.evaluation.task_manifest import run_tests_dir  # noqa: E402
from evocode.p1a import LiteLLMKeys, P1AClient  # noqa: E402


def wait(client: P1AClient, cid: str, timeout: float = 240.0) -> dict:
    deadline = time.time() + timeout
    state = {}
    while time.time() < deadline:
        state = client.get(cid)
        status = str(state.get("execution_status") or state.get("status") or "")
        if status in {"finished", "error", "failed", "stopped", "cancelled"}:
            return state
        time.sleep(2)
    client.interrupt(cid)
    return {"execution_status": "TIMEOUT"}


def main() -> int:
    ART.mkdir(parents=True, exist_ok=True)
    run_root = ROOT / ".runtime/v4-p1/fake-task"
    workspace = run_root / "warehouse-bugfix"
    if workspace.exists():
        shutil.rmtree(workspace)
    shutil.copytree(FIXTURE, workspace, ignore=shutil.ignore_patterns("__pycache__", ".git", "*.pyc"))
    _init_repo(workspace)
    before = run_tests_dir(workspace)
    task_text = (FIXTURE / "TASK.md").read_text(encoding="utf-8")
    keys = LiteLLMKeys("http://127.0.0.1:4000", (ROOT / ".runtime/r1/litellm-master").read_text().strip())
    client = P1AClient(P1A, (ROOT / ".runtime/p1a-api-key").read_text().strip())
    key = None
    result = {
        "schema": "v4-p1-fake-task-v1",
        "label": "New task path — Fake Upstream smoke",
        "tag": "FAKE_UPSTREAM",
        "task": "warehouse-bugfix",
        "real_llm_calls": 0,
        "fake_upstream": True,
        "model": "openai/fake-coder-good",
        "tests_before": before,
        "status": "ERROR",
        "error": "",
    }
    started = time.time()
    try:
        key = keys.create("v4p1-fake-task", "fake-coder-good", duration="10m",
                          rpm=10, max_parallel=1, max_budget=0.01)
        result["key_alias"] = "v4p1-fake-task"
        cid = client.create(workspace, "openai/fake-coder-good", key,
                            ["terminal", "file_editor"], 12, max_budget_per_run=0.01)
        result["conversation_id"] = cid
        client.send(cid, task_text, timeout=240)
        state = wait(client, cid)
        events = client.events(cid)
        after = run_tests_dir(workspace)
        diff = subprocess.run(["git", "-C", str(workspace), "diff"], text=True,
                              capture_output=True, timeout=20).stdout
        result.update({
            "status": state.get("execution_status", "UNKNOWN"),
            "tests_after": after,
            "passed": bool(before.get("passed") is False and after.get("passed") is True),
            "changed_files": _changed_files(workspace),
            "git_diff": diff,
            "final_response": client.final_response(cid),
            "events_count": len(events),
            "usage": state.get("stats", {}).get("usage_to_metrics", {}),
            "wall_seconds": round(time.time() - started, 2),
        })
    except Exception as e:
        result["error"] = str(e)[:800]
    finally:
        if key is not None:
            try:
                result["key_revocation"] = keys.revoke(key) == 200
                result["post_revoke_models_http"] = keys.check(key)
            except Exception as e:
                result["key_revocation_error"] = str(e)[:300]
    result["ok"] = bool(result.get("status") == "finished" and result.get("passed")
                        and result.get("post_revoke_models_http") == 401
                        and result.get("real_llm_calls") == 0)
    (ART / "fake_task.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({
        "ok": result["ok"], "status": result.get("status"), "passed": result.get("passed"),
        "tests": (result.get("tests_after") or {}).get("tests"),
        "conversation_id": result.get("conversation_id"),
        "key_401": result.get("post_revoke_models_http"),
        "real_llm_calls": 0,
    }, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
