#!/usr/bin/env python3
"""V3-P2C real validation: Scheduler v1 vs candidate v2 (4 runs)."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts/v3-p2c"
P1A = "http://127.0.0.1:8001"
LITELLM = "http://127.0.0.1:4000"
sys.path.insert(0, str(ROOT))

from evocode.authorization import AuthorizationError, verify_consumed  # noqa: E402
from evocode.evaluation.coder_eval import CoderEvalConfig, CoderEvalRunner  # noqa: E402
from evocode.evaluation.skill_conditions import condition_from_skill, freeze_conditions  # noqa: E402
from evocode.evaluation.v3p2_tasks import SPECS, build_manifest  # noqa: E402
from evocode.p1a import LiteLLMKeys, P1AClient  # noqa: E402


def alias_spend(alias: str) -> dict:
    sql = (
        "select count(*), coalesce(sum(spend),0), coalesce(sum(prompt_tokens),0), "
        "coalesce(sum(completion_tokens),0) from \"LiteLLM_SpendLogs\" "
        f"where metadata->>'user_api_key_alias' = '{alias}';"
    )
    for attempt in range(4):
        out = subprocess.check_output(
            ["psql", "-h", "127.0.0.1", "-p", "55432", "-U", "litellm", "-d", "litellm", "-Atc", sql],
            text=True, timeout=15,
        ).strip()
        calls, cost, prompt, completion = out.split("|")
        if int(calls) > 0 or attempt == 3:
            return {"calls": int(calls), "cost_usd": round(float(cost), 8),
                    "prompt_tokens": int(prompt), "completion_tokens": int(completion)}
        time.sleep(3)
    return {"calls": 0, "cost_usd": 0.0, "prompt_tokens": 0, "completion_tokens": 0}


def hard_success(r: dict) -> bool:
    return bool(
        (r.get("tests_after") or {}).get("passed")
        and r.get("changed_files")
        and not r.get("tests_modified")
        and not r.get("unrelated_changes")
        and (r.get("injection") or {}).get("ok")
    )


def complete_success(r: dict) -> bool:
    return bool(hard_success(r) and r.get("status") == "finished" and (r.get("final_response") or "").strip())


def main() -> int:
    try:
        auth = verify_consumed(
            ART / "authorization.json",
            expected_task="scheduler-bugfix",
            expected_model="evocode-deepseek",
            expected_scope="V3-P2C execution-strategy self-evolution",
            state_path=ROOT / ".runtime/authorization-consumed.json",
        )
    except AuthorizationError as exc:
        raise SystemExit(f"AUTHORIZATION_NOT_GRANTED: {exc}") from exc
    candidate = (ART / "candidate_v2.md").read_text(encoding="utf-8")
    opt = json.loads((ART / "optimizer_trace.json").read_text())
    if not opt.get("candidate_ok") or opt.get("candidate_sha256") != __import__("hashlib").sha256(candidate.encode()).hexdigest():
        raise SystemExit("CANDIDATE_HASH_MISMATCH")
    manifest = build_manifest()
    spec = next(s for s in SPECS if s.id == "scheduler-bugfix")
    task_text = (ROOT / spec.path / "TASK.md").read_text(encoding="utf-8")
    v1 = freeze_conditions(task_text)[2]
    v2 = condition_from_skill("V2", "Candidate v2", task_text, candidate,
                              skill_file="artifacts/v3-p2c/candidate_v2.md")
    order = [("V-B-1", "v1", v1), ("V-C-1", "v2", v2), ("V-C-2", "v2", v2), ("V-B-2", "v1", v1)]
    keys = LiteLLMKeys(LITELLM, (ROOT / ".runtime/r1/litellm-master").read_text().strip())
    client = P1AClient(P1A, (ROOT / ".runtime/p1a-api-key").read_text().strip())
    results = []
    started = time.time()
    for index, (label, arm, condition) in enumerate(order):
        cfg = CoderEvalConfig(
            artifact_dir=ART / "validation" / label,
            run_root=ROOT / f".runtime/v3-p2c/validation/{label}",
            client=client, key_manager=keys, mode="real",
            p1a_version="1.66.0", max_budget_per_run=0.05,
        )
        r = CoderEvalRunner(cfg, manifest).run_one(spec, condition, index)
        r["run_label"] = label
        r["arm"] = arm
        actual = alias_spend(r.get("key_alias", ""))
        r["actual_billing"] = actual
        r["hard_success"] = hard_success(r)
        r["complete_success"] = complete_success(r)
        r["agent_finished"] = r.get("status") == "finished"
        r["summary"] = (r.get("final_response") or "").strip()
        r["termination_reason"] = "MaxIterationsReached" if r.get("status") == "error" else r.get("status")
        results.append(r)
        (ART / "validation_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(json.dumps({"label": label, "arm": arm, "status": r.get("status"),
                          "hard": r["hard_success"], "complete": r["complete_success"],
                          "calls": actual["calls"], "cost": actual["cost_usd"],
                          "container": (r.get("container_audit") or {}).get("ok")}, indent=2))

    by = {r["run_label"]: r for r in results}
    pairs = [("V-B-1", "V-C-1"), ("V-B-2", "V-C-2")]
    v1_runs = [by[a] for a, _ in pairs]
    v2_runs = [by[b] for _, b in pairs]
    hard_v1 = sum(r["hard_success"] for r in v1_runs)
    hard_v2 = sum(r["hard_success"] for r in v2_runs)
    comp_v1 = sum(r["complete_success"] for r in v1_runs)
    comp_v2 = sum(r["complete_success"] for r in v2_runs)
    invalid = any(r.get("tests_modified") or r.get("unrelated_changes")
                  or not (r.get("injection") or {}).get("ok") for r in v2_runs)
    def error_code(r):
        for ev in r.get("events", []):
            if ev.get("kind") == "ConversationErrorEvent":
                return ev.get("code", "")
        return ""

    infra = any(
        r.get("status") not in {"finished", "error"}
        or (r.get("status") == "error" and error_code(r) != "MaxIterationsReached")
        or r.get("key_revocation_http") != 401
        or not (r.get("container_audit") or {}).get("ok")
        for r in results
    )
    hard_regression = any(a["hard_success"] and not b["hard_success"] for a, b in
                          ((by[x], by[y]) for x, y in pairs))
    complete_regression = any(a["complete_success"] and not b["complete_success"] for a, b in
                              ((by[x], by[y]) for x, y in pairs))
    if invalid:
        decision = "REJECT_INVALID"
    elif hard_regression:
        decision = "REJECT_REGRESSION"
    elif complete_regression:
        decision = "REJECT_REGRESSION"
    elif infra:
        decision = "VALIDATION_INCONCLUSIVE"
    elif hard_v2 >= hard_v1 and comp_v2 > comp_v1:
        decision = "ACCEPT"
    else:
        decision = "REJECT_NO_STRICT_IMPROVEMENT"
    gate = {
        "schema": "v3-p2c-gate-decision-v1",
        "status": "EXECUTED",
        "decision": decision,
        "hard_success": {"v1": hard_v1, "v2": hard_v2},
        "complete_success": {"v1": comp_v1, "v2": comp_v2},
        "paired_regression": {"hard": hard_regression, "complete": complete_regression},
        "invalid_candidate": invalid,
        "infrastructure_invalid": infra,
        "pairs": [{"v1": a, "v2": b,
                   "v1_hard": by[a]["hard_success"], "v2_hard": by[b]["hard_success"],
                   "v1_complete": by[a]["complete_success"], "v2_complete": by[b]["complete_success"]}
                  for a, b in pairs],
        "rule": "ACCEPT only if v2 hard>=v1, complete>v1, no paired regression/invalid/infra.",
        "wall_seconds": round(time.time() - started, 2),
    }
    (ART / "gate_decision.json").write_text(json.dumps(gate, indent=2), encoding="utf-8")
    print(json.dumps({"decision": decision, "hard": gate["hard_success"],
                      "complete": gate["complete_success"], "wall": gate["wall_seconds"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
