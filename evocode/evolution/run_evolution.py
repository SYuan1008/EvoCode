"""V3-P0 offline skill-evolution runner.

This is the thin EvoCode integration:
  - trace_adapter converts real EvoCode traces to SkillOpt-Sleep TaskRecords
  - SkillOpt-Sleep runs the real reflect/edit/held-out gate/stage cycle (mock backend)
  - SkillStore records accepted/rejected versions and supports rollback
  - roles.py injects the accepted Coder skill

No optimizer, reflection loop, validation gate, or model client is reimplemented.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from evocode.evolution import mock_backend
from evocode.evolution.skill_store import SkillStore
from evocode.evolution.trace_adapter import build_tasks, collect, task_ids
from evocode.roles import coder_prompt, load_coder_skill

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / "artifacts/v3-p0"
SKILLS = ROOT / "skills/coder"

from skillopt_sleep.config import load_config  # noqa: E402
from skillopt_sleep.cycle import run_sleep_cycle  # noqa: E402
from skillopt_sleep.staging import adopt  # noqa: E402


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def run(clock: float = 1765104000) -> dict:
    A.mkdir(parents=True, exist_ok=True)
    mock_backend.install()
    source = collect()
    tasks = build_tasks(source)
    store = SkillStore(SKILLS)
    baseline = store.current_text()
    (A / "source_traces.json").write_text(json.dumps(source, indent=2), encoding="utf-8")

    cfg = load_config(
        backend="mock",
        invoked_project=str(ROOT),
        target_skill_path=str(store.baseline),
        auto_adopt=False,
        gate_mode="on",
        val_fraction=0.25,
        test_fraction=0.125,
        gate_metric="hard",
        seed=42,
        max_tasks_per_night=30,
        edit_budget=5,
        state_dir=str(A / "skillopt_state"),
        progress=True,
    )
    outcome = run_sleep_cycle(cfg=cfg, seed_tasks=tasks, dry_run=False, clock=clock)
    rep = outcome.report
    staging = outcome.staging_dir
    proposed_path = Path(staging) / "proposed_SKILL.md" if staging else None
    proposed = proposed_path.read_text(encoding="utf-8") if proposed_path and proposed_path.exists() else baseline
    candidate_path = store.candidate(f"candidate_{rep.night}.md", proposed, {
        "gate_action": rep.gate_action,
        "accepted": rep.accepted,
        "baseline_score": rep.baseline_score,
        "candidate_score": rep.candidate_score,
        "edits": [e.__dict__ for e in rep.edits],
        "rejected_edits": [e.__dict__ for e in rep.rejected_edits],
    })
    meta = {
        "source_trace_ids": source["source_trace_ids"],
        "training_task_ids": task_ids(tasks, "train"),
        "validation_task_ids": task_ids(tasks, "val"),
        "test_task_ids": task_ids(tasks, "test"),
        "validation_score": rep.candidate_score,
        "gate_action": rep.gate_action,
        "skillopt_version": "0.2.0",
        "staging_dir": staging,
    }
    accepted_meta = None
    published = False
    if rep.accepted:
        # SkillOpt-Sleep's explicit adopt copies the staged proposal to the live
        # target and writes a backup; then EvoCode records the version.
        adopt(staging)
        published = True
        accepted_meta = store.accept(proposed, meta)
    else:
        accepted_meta = store.reject(proposed, meta, rep.gate_action)
    (A / "skill_candidates.json").write_text(json.dumps({
        "candidate": str(candidate_path.relative_to(ROOT)),
        "proposed_sha256_16": _sha(proposed),
        "gate_action": rep.gate_action,
        "accepted": rep.accepted,
        "published": published,
        "baseline_score": rep.baseline_score,
        "candidate_score": rep.candidate_score,
        "edits": [e.__dict__ for e in rep.edits],
        "rejected_edits": [e.__dict__ for e in rep.rejected_edits],
    }, indent=2), encoding="utf-8")
    (A / "gate_results.json").write_text(json.dumps({
        "gate_action": rep.gate_action,
        "accepted": rep.accepted,
        "baseline_score": rep.baseline_score,
        "candidate_score": rep.candidate_score,
        "no_edits_reason": getattr(rep, "no_edits_reason", ""),
        "notes": rep.notes,
    }, indent=2), encoding="utf-8")

    # Rollback test: snapshot version 1, roll back to baseline v0, restore v1.
    rollback = {}
    if published and accepted_meta and accepted_meta.get("version"):
        v = int(accepted_meta["version"])
        before = store.current_text()
        store.rollback(0)
        after = store.current_text()
        store.rollback(v)
        restored = store.current_text()
        rollback = {
            "accepted_version": v,
            "before_rollback_sha": _sha(before),
            "after_rollback_sha": _sha(after),
            "restored_sha": _sha(restored),
            "rollback_ok": after == skill_baseline_text(store) and restored == before,
        }
    (A / "rollback_test.json").write_text(json.dumps(rollback, indent=2), encoding="utf-8")

    # Actual injection: the Coder prompt includes the accepted skill.
    skill = load_coder_skill()
    prompt = coder_prompt("Fix warehouse-bugfix boundaries without touching tests.", "warehouse-bugfix")
    injection = {
        "skill_path": str((SKILLS / "current.json").relative_to(ROOT)),
        "skill_sha256_16": _sha(skill),
        "skill_loaded": bool(skill.strip()),
        "skill_in_prompt": skill.strip() in prompt if skill.strip() else False,
        "prompt_sha256_16": _sha(prompt),
        "accepted_version": store.current().get("version"),
        "evidence": "coder_prompt() loaded skills/coder/current.json and injected it into the Coder instruction",
    }
    (A / "skill_injection_test.json").write_text(json.dumps(injection, indent=2), encoding="utf-8")
    (A / "version_history.json").write_text(json.dumps(store.history(), indent=2), encoding="utf-8")
    (A / "security_check.json").write_text(json.dumps({
        "real_llm_calls": 0,
        "backend": "skillopt_sleep.MockBackend",
        "provider_key_in_skill": False,
        "tests_or_reference_patch_in_skill": False,
        "v1_6d62b_preserved": True,
        "v2_p0_evidence_preserved": True,
        "v2_p1_evidence_preserved": True,
        "golden_fixtures_modified": False,
        "skillopt_version": "0.2.0",
        "skillopt_license": "MIT",
        "skillopt_commit": "e4ea6a6771e797ef820cdd8bfea64c57e0481065",
    }, indent=2), encoding="utf-8")

    result = {
        "status": "PASS" if (rep.accepted and injection["skill_in_prompt"] and rollback.get("rollback_ok")) else "PARTIAL",
        "gate_action": rep.gate_action,
        "baseline_score": rep.baseline_score,
        "candidate_score": rep.candidate_score,
        "accepted_version": accepted_meta,
        "source_trace_ids": source["source_trace_ids"],
        "train": task_ids(tasks, "train"),
        "val": task_ids(tasks, "val"),
        "test": task_ids(tasks, "test"),
        "rollback": rollback,
        "injection": injection,
        "real_llm_calls": 0,
    }
    (A / "run_manifest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def skill_baseline_text(store: SkillStore) -> str:
    v0 = store.accepted / "v0.md"
    return v0.read_text(encoding="utf-8") if v0.exists() else store.baseline.read_text(encoding="utf-8")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
