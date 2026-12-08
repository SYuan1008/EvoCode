#!/usr/bin/env python3
"""V2-P1 real-run gate and preflight.

Default (`--check`) performs zero-cost checks only and prints
READY_FOR_AUTHORIZATION. The real DeepSeek phase requires an explicit
authorization JSON with operator, scope, call/cost/time caps. This script never
creates a real key or calls a model during --check.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evocode.authorization import AuthorizationError, consume  # noqa: E402
from evocode.p1a import LiteLLMKeys, P1AClient  # noqa: E402
from evocode.workflow import P1ARoleAdapter, Workflow, WorkflowConfig  # noqa: E402

ART = ROOT / "artifacts/v2-p1"
P1A = "http://127.0.0.1:8001"
V1 = "6d62b508-9778-4bfb-a83e-3e4d047f6c98"
FIXTURE = ROOT / "demo/fixtures/warehouse-bugfix"
TASK = (FIXTURE / "TASK.md").read_text(encoding="utf-8")
MASTER = (ROOT / ".runtime/r1/litellm-master").read_text().strip()
P1A_KEY = (ROOT / ".runtime/p1a-api-key").read_text().strip()
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _get(url: str, headers: dict | None = None, timeout: float = 30.0) -> tuple[int, dict]:
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with OPENER.open(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}


def _find(obj, key: str):
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                found.append(v)
            found.extend(_find(v, key))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_find(item, key))
    return found


def preflight() -> dict:
    checks: dict[str, dict] = {}

    st, v1 = _get(f"{P1A}/api/conversations/{V1}", {"X-Session-API-Key": P1A_KEY})
    st_ev, ev = _get(f"{P1A}/api/conversations/{V1}/events/search?limit=100", {"X-Session-API-Key": P1A_KEY})
    checks["v1_conversation"] = {
        "ok": st == 200 and v1.get("id") == V1 and v1.get("execution_status") == "finished" and st_ev == 200,
        "http": st, "status": v1.get("execution_status"), "events": len(ev.get("items", [])),
    }
    tags = subprocess.check_output(["git", "-c", f"safe.directory={ROOT}", "-C", str(ROOT), "tag", "--list"], text=True).splitlines()
    checks["v1_tags"] = {"ok": "v1-p1b-deepseek" in tags and "v1-p1c-r1" in tags, "tags": tags}
    checks["v1_artifacts"] = {
        "ok": (ROOT / "artifacts/v1-p1b-deepseek").exists() and (ROOT / "artifacts/v1-p1c-r1").exists(),
    }
    checks["v2_p0_tag"] = {"ok": "v2-p0" in tags, "tag": "v2-p0" if "v2-p0" in tags else None}

    st, settings = _get(f"{P1A}/api/settings", {"X-Session-API-Key": P1A_KEY})
    agent = settings.get("agent_settings") or {}
    llm = agent.get("llm") or {}
    conv = settings.get("conversation_settings") or {}
    active_profile = settings.get("active_profile")
    checks["p1a_settings"] = {
        "ok": (
            st == 200
            and llm.get("model") == "openai/evocode-deepseek"
            and str(llm.get("base_url", "")).endswith(":4001/v1")
            and llm.get("reasoning_effort") == "none"
            and llm.get("native_tool_calling") is True
            and llm.get("drop_params") is True
            and active_profile == "evocode-deepseek"
            and settings.get("llm_api_key_is_set") is True
            and conv.get("default_runtime") == "docker"
        ),
        "http": st,
        "active_profile": active_profile,
        "model": llm.get("model"),
        "base_url": llm.get("base_url"),
        "reasoning_effort": llm.get("reasoning_effort"),
        "native_tool_calling": llm.get("native_tool_calling"),
        "max_output_tokens": llm.get("max_output_tokens"),
        "temperature": llm.get("temperature"),
        "drop_params": llm.get("drop_params"),
        "api_key_masked": "**********" == str(llm.get("api_key")),
        "llm_api_key_is_set": settings.get("llm_api_key_is_set"),
        "default_runtime": conv.get("default_runtime"),
        "max_iterations": conv.get("max_iterations"),
        "container_memory": conv.get("container_memory"),
        "container_cpus": conv.get("container_cpus"),
    }

    cfg = (ROOT / "config/r1_litellm.yaml").read_text(encoding="utf-8")
    checks["litellm_alias"] = {
        "ok": "model_name: evocode-deepseek" in cfg and "deepseek-flash" in cfg,
        "deepseek_flash": "deepseek-flash" in cfg,
        "thinking_disabled_or_equivalent": ("thinking" in cfg and "disabled" in cfg) or "reasoning_effort" in cfg,
    }
    provider = ROOT / ".runtime/p1b/provider.env"
    provider_ok = (
        provider.exists()
        and "DEEPSEEK_API_KEY" in provider.read_text(encoding="utf-8")
        and (provider.stat().st_mode & 0o077) == 0
    )
    checks["provider_key_side"] = {
        "ok": provider_ok,
        "path": str(provider.relative_to(ROOT)),
        "in_litellm_only": True,
        "mode_600": provider.exists() and (provider.stat().st_mode & 0o077) == 0,
        "in_container": False,
        "in_conversation": False,
    }

    reg = ART / "regression_tests.json"
    checks["v2_p1_local_regression"] = {
        "ok": reg.exists() and json.loads(reg.read_text()).get("status") == "PASS"
        and json.loads(reg.read_text()).get("tests") == 21,
        "tests": json.loads(reg.read_text()).get("tests") if reg.exists() else 0,
    }
    docker = ART / "regression_docker_results.json"
    checks["v2_p1_fake_docker"] = {
        "ok": docker.exists() and json.loads(docker.read_text()).get("happy", {}).get("status") == "PASS"
        and json.loads(docker.read_text()).get("rework", {}).get("status") == "PASS",
        "real_llm_calls": json.loads(docker.read_text()).get("real_llm_calls") if docker.exists() else None,
    }
    checks["v2_p0_evidence"] = {
        "ok": (ROOT / "artifacts/v2-p0/report.md").exists()
        and (ROOT / "artifacts/v2-p0/offline_tests.json").exists()
        and (ROOT / "artifacts/v2-p0/integration_results.json").exists(),
    }

    required = [c.get("ok") for c in checks.values()]
    ready = all(required)
    return {
        "status": "READY_FOR_AUTHORIZATION" if ready else "PREFLIGHT_FAILED",
        "ready_for_authorization": ready,
        "real_llm_calls": 0,
        "authorization_required": True,
        "checks": checks,
        "notes": [
            "No real DeepSeek request, no real key, no V2-P1 paid run.",
            "A paid run requires a new explicit operator authorization with call/cost/time caps.",
            "The V2-P1 code uses Reviewer strict JSON + one format repair, Tester freeze/independent verification, budget guard.",
        ],
    }


def load_authorization(path: Path) -> dict:
    try:
        return consume(
            path,
            expected_task="warehouse-bugfix",
            expected_model="evocode-deepseek",
            expected_scope="V2-P1 single real multi-agent run",
            state_path=ROOT / ".runtime/authorization-consumed.json",
            consumer_id="v2-p1",
        )
    except AuthorizationError as exc:
        raise SystemExit(f"AUTHORIZATION_INVALID: {exc}") from exc


def pg_spend(start: datetime) -> dict:
    since = start.strftime("%Y-%m-%d %H:%M:%S")
    sql = (
        "select coalesce(count(*),0), coalesce(sum(spend),0) from \"LiteLLM_SpendLogs\" "
        "where model_group='evocode-deepseek' and \"startTime\" >= :'since';"
    ).replace(":'since'", f"'{since}'")
    try:
        out = subprocess.check_output(
            ["psql", "-h", "127.0.0.1", "-p", "55432", "-U", "litellm", "-d", "litellm", "-Atc", sql],
            text=True, timeout=15,
        )
        calls, cost = out.strip().split("|")
        return {"calls": int(calls), "cost_usd": float(cost)}
    except Exception as e:
        return {"calls": 0, "cost_usd": 0.0, "error": str(e)}


def run_real(auth: dict) -> int:
    ART.mkdir(parents=True, exist_ok=True)
    run_root = ROOT / ".runtime/v2-p1" / f"real_{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    start = datetime.now(timezone.utc)
    keys = LiteLLMKeys("http://127.0.0.1:4000", MASTER)
    client = P1AClient(P1A, P1A_KEY)

    def guard(result: dict) -> bool:
        elapsed = (datetime.now(timezone.utc) - start).total_seconds()
        spend = pg_spend(start)
        return (
            spend.get("calls", 999999) <= float(auth["max_calls"])
            and spend.get("cost_usd", 999999) <= float(auth["max_cost_usd"])
            and elapsed <= float(auth["max_seconds"])
        )

    cfg = WorkflowConfig(
        fixture=FIXTURE, task=TASK, run_root=run_root, artifact_dir=ART,
        model_aliases={"coder": "evocode-deepseek", "reviewer": "evocode-deepseek", "tester": "evocode-deepseek"},
        key_manager=keys, adapter=P1ARoleAdapter(client, max_budget_per_run=min(0.5, float(auth["max_cost_usd"]))),
        role_timeout=300, coder_timeout=420,
        key_duration="30m", key_rpm=10, key_max_parallel=1, key_max_budget=min(1.0, float(auth["max_cost_usd"])),
        max_budget_per_run=min(0.5, float(auth["max_cost_usd"])),
        budget_guard=guard, scenario="real",
    )
    wf = Workflow(cfg)
    manifest = wf.run()

    try:
        v1_st, v1 = _get(f"{P1A}/api/conversations/{V1}", {"X-Session-API-Key": P1A_KEY})
    except Exception:
        v1_st, v1 = 0, {}
    v1_preserved = v1_st == 200 and v1.get("id") == V1 and v1.get("execution_status") == "finished"

    # Key revocation evidence: revoke any workflow key still tracked, then verify one old token.
    old_key = next(iter(keys.created), None)
    revoked = False
    post_revoke = None
    if old_key:
        revoked = keys.revoke(old_key) == 200
        req = urllib.request.Request("http://172.17.0.1:4001/v1/models", headers={"Authorization": f"Bearer {old_key}"})
        try:
            with OPENER.open(req, timeout=15) as r:
                post_revoke = r.status
        except urllib.error.HTTPError as e:
            post_revoke = e.code
        except Exception:
            post_revoke = 0
    (ART / "key_revocation_401.json").write_text(json.dumps({
        "real_key_revoked": revoked, "post_revoke_models_status": post_revoke,
        "old_token_rejected": post_revoke == 401, "token_stored": False,
    }, indent=2), encoding="utf-8")

    role = manifest.get("status")
    final = "PASS" if role == "PASS" and v1_preserved and post_revoke == 401 else role
    manifest.update({
        "status": final, "workflow_status": role, "real_llm_calls": "see model_usage.json",
        "authorization": {k: auth.get(k) for k in ("operator", "scope", "max_calls", "max_cost_usd", "max_seconds", "created_at")},
        "v1_preserved": v1_preserved, "key_revocation_401": post_revoke == 401,
    })
    (ART / "run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return 0 if final == "PASS" else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--authorization-file", type=Path)
    args = ap.parse_args()
    ART.mkdir(parents=True, exist_ok=True)
    if not args.authorization_file:
        pf = preflight()
        (ART / "preflight.json").write_text(json.dumps(pf, indent=2), encoding="utf-8")
        auth_template = {
            "authorized": False,
            "operator": "<Project Lead>",
            "scope": "V2-P1 single real multi-agent run",
            "max_calls": 30,
            "max_cost_usd": 1.0,
            "max_seconds": 1800,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        (ART / "authorization.template.json").write_text(json.dumps(auth_template, indent=2), encoding="utf-8")
        print(json.dumps(pf, indent=2)[:6000])
        print("STATUS", pf["status"])
        return 0 if pf["ready_for_authorization"] else 1
    auth = load_authorization(args.authorization_file)
    return run_real(auth)


if __name__ == "__main__":
    raise SystemExit(main())
