#!/usr/bin/env python3
"""Zero-cost data layer for the EvoCode V4 unified console."""
from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
P1A = "http://127.0.0.1:8001"
GATEWAY = "http://172.17.0.1:4001"
CANVAS = "http://127.0.0.1:8000"
ART = ROOT / "artifacts"
SNAPSHOT = Path(__file__).with_name("snapshot.json")

SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{10,}|DEEPSEEK_API_KEY\s*=\s*\S+|"
    r"LITELLM_MASTER_KEY\s*=\s*\S+|api_key\s*[:=]\s*[\"']?[A-Za-z0-9_-]{16,})",
    re.I,
)


def clean(value: Any) -> Any:
    if isinstance(value, str):
        return SECRET_RE.sub("[REDACTED]", value)
    if isinstance(value, list):
        return [clean(x) for x in value]
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()
                if k.lower() not in {"api_key", "token", "secret", "password"}}
    return value


def rj(path: str, default=None):
    p = ROOT / path
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def read(path: str) -> str:
    p = ROOT / path
    return p.read_text(encoding="utf-8") if p.exists() else ""


def http_status(url: str) -> int | None:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url, timeout=2) as r:
            return r.status
    except Exception:
        return None


def p1a_info() -> dict:
    try:
        key = (ROOT / ".runtime/p1a-api-key").read_text().strip()
        req = urllib.request.Request(P1A + "/server_info", headers={"X-Session-API-Key": key})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=3) as r:
            d = json.loads(r.read().decode())
        return {
            "version": d.get("version"),
            "runtime": d.get("conversation_runtime") or d.get("runtime"),
            "usable_tools": [t for t in d.get("usable_tools", []) if t in {"terminal", "file_editor"}],
            "uptime": d.get("uptime"),
        }
    except Exception as e:
        return {"version": None, "runtime": None, "error": str(e)[:120]}


def status() -> dict:
    p1a = p1a_info()
    return {
        "canvas": {"label": "Agent Canvas", "url": CANVAS + "/canvas",
                   "http": http_status(CANVAS + "/canvas"), "note": "official OpenHands UI"},
        "p1a": {"label": "Agent Server", "url": P1A,
                "http": http_status(P1A + "/health"), "note": "OpenHands 1.66.0"},
        "gateway": {"label": "LiteLLM Gateway", "url": "http://127.0.0.1:4000",
                    "http": http_status(GATEWAY + "/health"), "note": "provider keys stay server-side"},
        "docker": {"label": "Docker runtime", "http": 200 if p1a.get("runtime") == "docker" else None,
                   "note": p1a.get("runtime") or "not reported"},
        "p1a_info": p1a,
        "model_calls": 0,
    }


def cost_overview() -> dict:
    v1 = rj("artifacts/v1-p1c-r1/model_usage.json", {})["total"]
    v2 = rj("artifacts/v2-p1/model_usage.json", {})["total"]
    p1b = rj("artifacts/v3-p1b/cost_summary.json", {})
    p2b = rj("artifacts/v3-p2b/run_manifest.json", {})
    p2c = rj("artifacts/v3-p2c/run_manifest.json", {})
    rows = [
        {"id": "v1", "name": "V1 single agent", "calls": v1["calls"], "tokens": v1["total_tokens"], "cost": v1["cost_usd"]},
        {"id": "v2", "name": "V2 multi-agent", "calls": v2["calls"], "tokens": v2["total_tokens"], "cost": v2["cost_usd"]},
        {"id": "v3p1b", "name": "V3-P1B A/B/C", "calls": p1b["actual_calls"], "tokens": p1b["actual_tokens"], "cost": p1b["litellm_actual_cost_usd"]},
        {"id": "v3p2b", "name": "V3-P2B Ledger", "calls": p2b["coder_calls"], "tokens": p2b["tokens"]["prompt"] + p2b["tokens"]["completion"], "cost": p2b["cost_usd"]},
        {"id": "v3p2c", "name": "V3-P2C Scheduler", "calls": p2c["coder_calls"] + p2c["optimizer_calls"], "tokens": p2c.get("gate", {}).get("tokens", {}).get("coder", 0) + p2c.get("gate", {}).get("tokens", {}).get("optimizer", 0), "cost": p2c["cost_usd"]},
    ]
    real = {
        "calls": sum(x["calls"] for x in rows),
        "tokens": sum(x["tokens"] for x in rows),
        "cost": round(sum(x["cost"] for x in rows), 8),
    }
    fake = {"calls": 0, "tokens": 240, "cost": 0.0,
            "note": "V2-P0 / V3-P0 / V3-P2A used Fake Upstream or MockBackend only; not billed."}
    return {"real": real, "fake": fake, "rows": rows}


def skill() -> dict:
    current = rj("skills/coder/current.json", {"version": 1, "file": "v1.md"})
    text = read("skills/coder/baseline.md")
    history = rj("skills/coder/history.json", [])
    return {
        "current": current,
        "content": text,
        "hash": "6ec359025b1ea36d" if current.get("version") == 1 else "",
        "history": history,
        "rejected_v2": read("skills/coder/rejected/v2.md"),
    }


def overview() -> dict:
    costs = cost_overview()
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "title": "EvoCode",
        "subtitle": "A real, traceable self-evolving coding-agent product",
        "stats": {
            "real_calls": costs["real"]["calls"],
            "real_cost": costs["real"]["cost"],
            "real_tokens": costs["real"]["tokens"],
            "real_runs": 14,
            "experiments": 5,
            "current_skill": "v1",
        },
        "architecture": [
            {"title": "Agent Canvas", "sub": "official OpenHands UI", "tag": "UPSTREAM", "detail": "Reused, not rewritten; port 8000"},
            {"title": "EvoCode Console", "sub": "project control plane", "tag": "EVOCODE", "detail": "Five modules, read-only history"},
            {"title": "Agent Server", "sub": "OpenHands 1.66.0", "tag": "UPSTREAM", "detail": "P1A Docker runtime, port 8001"},
            {"title": "LiteLLM Gateway", "sub": "model boundary", "tag": "UPSTREAM", "detail": "keys stay server-side, port 4000"},
            {"title": "SkillStore", "sub": "v1 current / v2 rejected", "tag": "EVOCODE", "detail": "versioned, rollback-capable"},
        ],
        "services": status(),
        "costs": costs,
        "skill": {"current": skill()["current"], "hash": skill()["hash"]},
        "history": [
            {"id": "v1", "name": "V1 real single agent", "task": "percent-discount", "status": "8/8 tests", "tag": "REAL", "calls": 11, "cost": 0.0042934},
            {"id": "v2", "name": "V2 real multi-agent", "task": "warehouse-discount", "status": "APPROVE / 8/8", "tag": "REAL", "calls": 21, "cost": 0.0092683},
            {"id": "v3p1b", "name": "V3-P1B skill effect", "task": "cache + csv", "status": "2/2 all arms", "tag": "REAL", "calls": 33, "cost": 0.01123463},
            {"id": "v3p2b", "name": "V3-P2B Ledger", "task": "ledger-bugfix", "status": "code 2/2, complete 0/2", "tag": "REAL", "calls": 24, "cost": 0.01315827},
            {"id": "v3p2c", "name": "V3-P2C Scheduler", "task": "scheduler-bugfix", "status": "gate reject", "tag": "REAL", "calls": 24, "cost": 0.01291042},
        ],
    }


def _v1_timeline() -> list[dict]:
    data = rj("artifacts/v1-p1c-r1/agent_trace.json", {})
    out = []
    for ev in data.get("items", []):
        kind = ev.get("kind")
        if kind == "MessageEvent" and ev.get("source") == "user":
            texts = [c.get("text", "") for c in (ev.get("llm_message", {}).get("content") or []) if isinstance(c, dict)]
            out.append({"type": "user", "text": clean(" ".join(texts))[:1200]})
        elif kind == "ActionEvent":
            action = ev.get("action") or {}
            out.append({"type": "tool", "tool": ev.get("tool_name"),
                        "command": clean(str(action.get("command") or action.get("path") or ""))[:900]})
        elif kind == "ObservationEvent":
            obs = ev.get("observation") or {}
            texts = [c.get("text", "") for c in (obs.get("content") or []) if isinstance(c, dict)]
            out.append({"type": "observation", "text": clean(" ".join(texts))[:1000]})
    return out[:60]


def run_plan() -> dict:
    fake = rj("artifacts/v4-p1/fake_task.json", None)
    if fake is None and SNAPSHOT.exists():
        try:
            fake = json.loads(SNAPSHOT.read_text(encoding="utf-8")).get("coding", {}).get("fake_task")
        except Exception:
            fake = None
    return {
        "schema": "v4-p1-run-plan-v1",
        "status": "AUTHORIZATION_REQUIRED_FOR_PAID_RUNS",
        "real_llm_calls": 0,
        "authorization_required": True,
        "web_execution": False,
        "note": "The web console never exposes a host-shell execution endpoint. Paid runs use the official Canvas or an authorized CLI command.",
        "options": [
            {"id": "canvas", "label": "Single Agent — official Canvas",
             "kind": "web", "url": CANVAS + "/canvas",
             "note": "Use the existing Canvas backend at 127.0.0.1:8001; a new paid run needs an explicit authorization."},
            {"id": "multi", "label": "Multi-Agent — authorized CLI",
             "kind": "cli",
             "command": "python3 scripts/v2_p1_real.py --authorization-file artifacts/v2-p1/authorization.json",
             "note": "Coder → Reviewer → Tester. Fill a new authorization file; no new authorization is granted by this page."},
            {"id": "fake", "label": "New task path — Fake Upstream smoke",
             "kind": "cli", "command": "python3 scripts/v4_p1_fake_task.py",
             "note": "Real P1A/Docker path with a fake model; zero provider calls. It verifies submit → tools → tests → result回传."},
        ],
        "fake_task": fake,
    }


def coding() -> dict:
    m = rj("artifacts/v1-p1c-r1/run_metadata.json", {})
    return {
        "id": "v1-p1c-r1",
        "label": "V1 — Real single-agent Coding Agent",
        "tag": "REAL",
        "task": "Fix percent-discount boundary validation",
        "conversation_id": m.get("conversation", {}).get("id"),
        "status": m.get("conversation", {}).get("execution_status"),
        "canvas_url": CANVAS + "/canvas",
        "trace": _v1_timeline(),
        "diff": clean(read("artifacts/v1-p1c-r1/git_diff.patch")),
        "tests_before": read("artifacts/v1-p1c-r1/tests_before.log"),
        "tests_after": read("artifacts/v1-p1c-r1/tests_after.log"),
        "usage": m.get("model_usage", {}),
        "final_response": rj("artifacts/v1-p1c-r1/final_response.json", {}).get("final_response", ""),
        "security": {"container": m.get("container", {}), "key_401": m.get("key_revocation", {})},
        "run_card": {"mode": "history replay", "paid": False, "authorization": "not required for replay",
                     "new_run": "disabled in this demo; requires a new paid authorization"},
        "run_plan": run_plan(),
        "fake_task": rj("artifacts/v4-p1/fake_task.json", None),
    }


def workflows() -> dict:
    t = rj("artifacts/v2-p1/workflow_trace.json", {})
    m = rj("artifacts/v2-p1/model_usage.json", {})
    roles = []
    for name, r in (t.get("roles") or {}).items():
        roles.append({
            "role": name, "status": r.get("status"), "conversation_id": r.get("conversation_id"),
            "duration": r.get("duration"), "final": clean(r.get("final", ""))[:1800],
            "tool_calls": [{"tool": x.get("tool"), "command": clean(str((x.get("action") or {}).get("command") or (x.get("action") or {}).get("path") or ""))[:500]}
                           for x in (r.get("tool_calls") or [])],
            "diff": clean(r.get("diff", "")),
            "tests": r.get("tests"),
            "usage": (r.get("usage") or {}).get("default", {}).get("accumulated_token_usage", {}),
        })
    rework = rj("artifacts/v2-p0/integration_rework/integration_result.json", {})
    return {
        "id": "v2-p1",
        "label": "V2 — Real Coder → Reviewer → Tester",
        "tag": "REAL",
        "task": "Warehouse discount boundaries",
        "status": t.get("status"),
        "roles": roles,
        "review": rj("artifacts/v2-p1/review_report.json", {}),
        "test": rj("artifacts/v2-p1/test_report.json", {}),
        "usage": m,
        "diff": clean(read("artifacts/v2-p1/git_diff.patch")),
        "rework_case": {
            "tag": "MOCK",
            "label": "V2-P0 Fake Upstream rework",
            "note": "Engineering verification only — not the real V2-P1 run.",
            "decision": rework.get("review_decision"),
            "rounds": rework.get("review_rounds", []),
            "conversation_ids": [x.get("reviewer_conversation_id") for x in rework.get("review_rounds", [])],
        },
    }


def _eval_rows() -> list[dict]:
    rows = []
    v1 = rj("artifacts/v1-p1c-r1/run_metadata.json", {})
    rows.append({"id": "v1", "experiment": "V1", "task": "percent-discount", "condition": "single-agent",
                 "hard": True, "complete": True, "calls": v1.get("model_usage", {}).get("calls"),
                 "prompt": v1.get("model_usage", {}).get("prompt_tokens"), "completion": v1.get("model_usage", {}).get("completion_tokens"),
                 "cost": v1.get("model_usage", {}).get("cost_usd"), "wall": None, "skill": "—", "tag": "REAL",
                 "evidence": "v1", "conversation": v1.get("conversation", {}).get("id")})
    v2 = rj("artifacts/v2-p1/model_usage.json", {})
    wt = rj("artifacts/v2-p1/workflow_trace.json", {})
    rows.append({"id": "v2", "experiment": "V2-P1", "task": "warehouse-discount", "condition": "coder→reviewer→tester",
                 "hard": True, "complete": True, "calls": v2.get("total", {}).get("calls"),
                 "prompt": v2.get("total", {}).get("prompt_tokens"), "completion": v2.get("total", {}).get("completion_tokens"),
                 "cost": v2.get("total", {}).get("cost_usd"),
                 "wall": round(sum(float(r.get("duration") or 0) for r in (wt.get("roles") or {}).values()), 2),
                 "skill": "—", "tag": "REAL", "evidence": "v2",
                 "conversation": [r.get("conversation_id") for r in (wt.get("roles") or {}).values()]})
    p1b = rj("artifacts/v3-p1b/per_run_results.json", [])
    p1bc = rj("artifacts/v3-p1b/cost_summary.json", {}).get("per_run", [])
    p1ba = rj("artifacts/v3-p1b/cost_summary.json", {}).get("per_alias", [])
    for i, r in enumerate(p1b):
        c = p1bc[i] if i < len(p1bc) else {}
        rows.append({"id": f"p1b-{i}", "experiment": "V3-P1B", "task": r.get("task"),
                     "condition": r.get("condition"), "hard": bool(r.get("passed")), "complete": r.get("status") == "finished",
                     "calls": (p1ba[i].get("calls") if i < len(p1ba) else None),
                     "prompt": c.get("prompt_tokens"), "completion": c.get("completion_tokens"),
                     "cost": c.get("cost_usd"), "wall": c.get("duration_seconds"),
                     "skill": {"A": "none", "B": "v0", "C": "v1"}.get(r.get("condition"), r.get("condition")),
                     "tag": "REAL", "evidence": f"p1b-{i}", "conversation": r.get("conversation_id")})
    p2b = rj("artifacts/v3-p2b/training_results.json", [])
    for r in p2b:
        rows.append({"id": r.get("run_label"), "experiment": "V3-P2B", "task": "ledger-bugfix",
                     "condition": r.get("run_label"), "hard": bool(r.get("hard_success")),
                     "complete": bool(r.get("agent_finished")),
                     "calls": r.get("actual_billing", {}).get("calls"),
                     "prompt": r.get("actual_billing", {}).get("prompt_tokens"),
                     "completion": r.get("actual_billing", {}).get("completion_tokens"),
                     "cost": r.get("actual_billing", {}).get("cost_usd"), "wall": r.get("wall_seconds"),
                     "skill": "none" if r.get("run_label") == "T-A" else "v1",
                     "tag": "REAL", "evidence": f"p2b-{r.get('run_label')}", "conversation": r.get("conversation_id")})
    p2c = rj("artifacts/v3-p2c/validation_results.json", [])
    for r in p2c:
        rows.append({"id": r.get("run_label"), "experiment": "V3-P2C", "task": "scheduler-bugfix",
                     "condition": r.get("arm"), "hard": bool(r.get("hard_success")),
                     "complete": bool(r.get("complete_success")),
                     "calls": r.get("actual_billing", {}).get("calls"),
                     "prompt": r.get("actual_billing", {}).get("prompt_tokens"),
                     "completion": r.get("actual_billing", {}).get("completion_tokens"),
                     "cost": r.get("actual_billing", {}).get("cost_usd"), "wall": None,
                     "skill": "v1" if r.get("arm") == "v1" else "v2-candidate",
                     "tag": "REAL", "evidence": f"p2c-{r.get('run_label')}", "conversation": r.get("conversation_id")})
    rows.append({"id": "p2c-opt", "experiment": "V3-P2C", "task": "scheduler-bugfix",
                 "condition": "optimizer reflection", "hard": None, "complete": None, "calls": 1,
                 "prompt": 864, "completion": 193, "cost": 0.0004908, "wall": 8.89,
                 "skill": "v1 → candidate", "tag": "REAL", "evidence": "v3p2c-opt", "conversation": None})
    rows.append({"id": "v2p0-rework", "experiment": "V2-P0", "task": "warehouse-rework", "condition": "fake rework",
                 "hard": True, "complete": True, "calls": 0, "prompt": 0, "completion": 0, "cost": 0.0,
                 "wall": 0.6, "skill": "—", "tag": "MOCK", "evidence": "v2p0", "conversation": None})
    return rows


def evaluation() -> dict:
    return {
        "rows": _eval_rows(),
        "notes": [
            "V3-P1B: no correctness difference between no-skill, v0, and v1 — 2/2 all arms.",
            "V3-P2B: code correctness 2/2, normal completion 0/2 — both runs hit max_iterations.",
            "V3-P2C: v1 and v2 both hard/complete 2/2; candidate rejected. Observed (not proven) efficiency: -23.1% calls, -28.6% tokens, -31.1% cost.",
            "Do not compare V1/V2 scores across different tasks as a multi-agent benefit.",
        ],
        "legend": {"REAL": "paid DeepSeek or real local execution", "MOCK": "Fake Upstream / MockBackend, not a capability result"},
    }


def evolution() -> dict:
    ta_raw = rj("artifacts/v3-p2c/trace_analysis.json", {})
    ta = {"findings": ta_raw.get("findings", {}), "runs": [
        {k: r.get(k) for k in ("label","conversation_id","status","termination_reason","action_count",
                               "source_edit_count","test_action_count","first_test_pass_index",
                               "actions_after_first_pass","test_actions_after_first_pass","finish_called",
                               "hard_success","duplicate_test_commands","duplicate_read_commands")}
        for r in ta_raw.get("runs", [])
    ]}
    opt = rj("artifacts/v3-p2c/optimizer_trace.json", {})
    gate = rj("artifacts/v3-p2c/gate_decision.json", {})
    val = [{k: r.get(k) for k in ("run_label","arm","status","hard_success","complete_success",
                                  "actual_billing","conversation_id","prompt_sha256_16","skill_sha256_16",
                                  "tests_modified","unrelated_changes","injection","termination_reason")}
           for r in rj("artifacts/v3-p2c/validation_results.json", [])]
    mock = rj("artifacts/v3-p0/run_manifest.json", {})
    sh = skill()
    return {
        "id": "v3-p2c",
        "label": "V3-P2C — Real execution-strategy self-evolution",
        "traces": ta,
        "reflection": {
            "tag": "REAL", "status": opt.get("status"),
            "raw": clean(opt.get("raw_reflect_reply", ""))[:5000],
            "edits": opt.get("edits", []),
            "candidate": read("artifacts/v3-p2c/candidate_v2.md"),
            "diff": clean(read("artifacts/v3-p2c/skill_diff.patch")),
            "billing": opt.get("billing", {}),
        },
        "validation": val,
        "gate": gate,
        "skill": sh,
        "mock": {
            "tag": "MOCK",
            "label": "V3-P0 Mock accept + rollback (offline)",
            "gate_action": mock.get("gate_action"),
            "baseline_score": mock.get("baseline_score"),
            "candidate_score": mock.get("candidate_score"),
            "accepted_version": mock.get("accepted_version", {}).get("version"),
            "rollback_ok": (mock.get("rollback") or {}).get("rollback_ok"),
            "note": "Mock accept/rollback is historical verification; it does not mean real v2 was adopted.",
        },
    }


def evidence(ev_id: str) -> dict:
    if ev_id == "v1":
        return {"title": "V1 real evidence", "diff": clean(read("artifacts/v1-p1c-r1/git_diff.patch")),
                "tests": read("artifacts/v1-p1c-r1/tests_after.log"),
                "final": rj("artifacts/v1-p1c-r1/final_response.json", {}).get("final_response", "")}
    if ev_id == "v2":
        return {"title": "V2-P1 real evidence", "review": rj("artifacts/v2-p1/review_report.json", {}),
                "test": rj("artifacts/v2-p1/test_report.json", {}),
                "diff": clean(read("artifacts/v2-p1/git_diff.patch"))}
    if ev_id == "v2p0":
        return {"title": "V2-P0 Fake Upstream rework", "tag": "MOCK",
                "result": rj("artifacts/v2-p0/integration_rework/integration_result.json", {}),
                "note": "Fake Upstream engineering verification only."}
    if ev_id.startswith("p1b-"):
        i = int(ev_id.split("-")[1])
        r = rj("artifacts/v3-p1b/per_run_results.json", [])[i]
        return {"title": f"V3-P1B {r.get('task')} {r.get('condition')}", "tag": "REAL",
                "tests_before": r.get("tests_before"), "tests_after": r.get("tests_after"),
                "diff": clean(r.get("git_diff", "")), "events": len(r.get("events", []))}
    if ev_id.startswith("p2b-"):
        label = ev_id.split("-", 1)[1]
        r = next((x for x in rj("artifacts/v3-p2b/training_results.json", []) if x.get("run_label") == label), {})
        return {"title": f"V3-P2B {label}", "tag": "REAL", "trace": r,
                "note": "Code success; normal completion failed at max_iterations."}
    if ev_id.startswith("p2c-"):
        label = ev_id.split("-", 1)[1]
        r = next((x for x in rj("artifacts/v3-p2c/validation_results.json", []) if x.get("run_label") == label), {})
        return {"title": f"V3-P2C {label}", "tag": "REAL", "result": r}
    if ev_id == "v3p2c-opt":
        return {"title": "V3-P2C raw reflection", "tag": "REAL",
                "optimizer": rj("artifacts/v3-p2c/optimizer_trace.json", {}),
                "candidate": read("artifacts/v3-p2c/candidate_v2.md"),
                "diff": clean(read("artifacts/v3-p2c/skill_diff.patch")),
                "gate": rj("artifacts/v3-p2c/gate_decision.json", {})}
    return {"error": "unknown evidence id"}


def snapshot_section(name: str) -> dict:
    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    if name == "overview":
        data["overview"]["services"] = status()
    return data.get(name, {})


def all_data() -> dict:
    # The release copy ships a sanitized evidence snapshot instead of raw
    # artifacts. Live service status is refreshed on every request.
    if not (ROOT / "artifacts").exists() and SNAPSHOT.exists():
        data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        data["overview"]["services"] = status()
        data["overview"]["generated_at"] = datetime.now(timezone.utc).isoformat()
        data["coding"]["run_plan"] = run_plan()
        return data
    return {
        "overview": overview(),
        "coding": coding(),
        "workflows": workflows(),
        "evolution": evolution(),
        "evaluation": evaluation(),
    }
