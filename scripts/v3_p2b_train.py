#!/usr/bin/env python3
"""V3-P2B Phase 1: real Ledger Coder run (T-A no skill or T-B v1)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts/v3-p2b"
P1A = "http://127.0.0.1:8001"
LITELLM = "http://127.0.0.1:4000"
sys.path.insert(0, str(ROOT))

from evocode.authorization import AuthorizationError, consume  # noqa: E402
from evocode.evaluation.coder_eval import CoderEvalConfig, CoderEvalRunner  # noqa: E402
from evocode.evaluation.skill_conditions import freeze_conditions  # noqa: E402
from evocode.evaluation.v3p2_tasks import SPECS, build_manifest  # noqa: E402
from evocode.p1a import LiteLLMKeys, P1AClient  # noqa: E402


def load_auth() -> dict:
    try:
        return consume(
            ART / "authorization.json",
            expected_task="ledger-bugfix",
            expected_model="evocode-deepseek",
            expected_scope="V3-P2B real LLM-driven skill self-evolution",
            state_path=ROOT / ".runtime/authorization-consumed.json",
            consumer_id="v3-p2b",
        )
    except AuthorizationError as exc:
        raise SystemExit(f"AUTHORIZATION_INVALID: {exc}") from exc


def alias_spend(alias: str) -> dict:
    sql = (
        "select count(*), coalesce(sum(spend),0), coalesce(sum(prompt_tokens),0), "
        "coalesce(sum(completion_tokens),0) from \"LiteLLM_SpendLogs\" "
        f"where metadata->>'user_api_key_alias' = '{alias}';"
    )
    try:
        out = subprocess.check_output(
            ["psql", "-h", "127.0.0.1", "-p", "55432", "-U", "litellm", "-d", "litellm", "-Atc", sql],
            text=True, timeout=15,
        ).strip()
        calls, cost, prompt, completion = out.split("|")
        return {"calls": int(calls), "cost_usd": round(float(cost), 8),
                "prompt_tokens": int(prompt), "completion_tokens": int(completion)}
    except Exception as e:
        return {"calls": 0, "cost_usd": 0.0, "prompt_tokens": 0, "completion_tokens": 0, "error": str(e)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--condition", choices=["A", "C"], required=True, help="A=No Skill, C=v1")
    args = ap.parse_args()
    auth = load_auth()
    ART.mkdir(parents=True, exist_ok=True)
    manifest = build_manifest()
    frozen = json.loads((ROOT / "artifacts/v3-p2a/task_manifest.json").read_text())
    for tid, entry in manifest["tasks"].items():
        if entry["task_hash"] != frozen["tasks"][tid]["task_hash"] or entry["tests_hash"] != frozen["tasks"][tid]["tests_hash"]:
            raise SystemExit(f"FROZEN_TASK_CHANGED: {tid}")
    spec = next(s for s in SPECS if s.id == "ledger-bugfix")
    task_text = (ROOT / spec.path / "TASK.md").read_text(encoding="utf-8")
    conditions = freeze_conditions(task_text)
    condition = conditions[0] if args.condition == "A" else conditions[2]
    # Budget before the paid call.
    prior = json.loads((ART / "usage_ledger.json").read_text()) if (ART / "usage_ledger.json").exists() else {"agent_runs": 0, "coder_calls": 0, "cost_usd": 0.0, "started": None}
    if prior.get("agent_runs", 0) >= 8 or prior.get("coder_calls", 0) >= 70 or prior.get("cost_usd", 0) >= 0.15:
        raise SystemExit("BUDGET_LIMIT")
    keys = LiteLLMKeys(LITELLM, (ROOT / ".runtime/r1/litellm-master").read_text().strip())
    client = P1AClient(P1A, (ROOT / ".runtime/p1a-api-key").read_text().strip())
    cfg = CoderEvalConfig(
        artifact_dir=ART / f"train-{args.condition}",
        run_root=ROOT / f".runtime/v3-p2b/train/{args.condition}",
        client=client, key_manager=keys, mode="real",
        p1a_version="1.66.0", max_budget_per_run=0.05,
    )
    started = time.time()
    result = CoderEvalRunner(cfg, manifest).run_one(spec, condition, 0 if args.condition == "A" else 1)
    result["phase"] = "train"
    result["run_label"] = "T-A" if args.condition == "A" else "T-B"
    alias = result.get("key_alias", "")
    actual = alias_spend(alias)
    result["actual_billing"] = actual
    result["wall_seconds"] = round(time.time() - started, 2)
    if result.get("injection", {}).get("ok") is not True:
        result["classification"] = "INVALID_INJECTION"
    elif result.get("status") != "finished":
        result["classification"] = "ENGINEERING_FAILURE"
    elif result.get("passed"):
        result["classification"] = "CODE_SUCCESS"
    else:
        result["classification"] = "CODE_FAILURE"
    result["container_audit_ok"] = bool((result.get("container_audit") or {}).get("ok"))
    path = ART / f"training_{result['run_label']}.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    results_path = ART / "training_results.json"
    existing = json.loads(results_path.read_text()) if results_path.exists() else []
    existing = [r for r in existing if r.get("run_label") != result["run_label"]]
    existing.append(result)
    results_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    ledger = {
        "agent_runs": prior.get("agent_runs", 0) + 1,
        "coder_calls": prior.get("coder_calls", 0) + actual.get("calls", 0),
        "optimizer_calls": prior.get("optimizer_calls", 0),
        "cost_usd": round(prior.get("cost_usd", 0.0) + actual.get("cost_usd", 0.0), 8),
        "started": prior.get("started") or datetime.now(timezone.utc).isoformat(),
    }
    (ART / "usage_ledger.json").write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    print(json.dumps({
        "run_label": result["run_label"], "classification": result["classification"],
        "passed": result.get("passed"), "status": result.get("status"),
        "conversation_id": result.get("conversation_id"),
        "container_audit_ok": result["container_audit_ok"],
        "actual": actual, "wall_seconds": result["wall_seconds"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
