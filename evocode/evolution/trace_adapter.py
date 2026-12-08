"""Thin EvoCode -> SkillOpt-Sleep trace adapter.

Only converts existing OpenHands/P1A artifacts into SkillOpt-Sleep TaskRecords.
No optimizer, gate, reflection, or model client is reimplemented here.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from skillopt_sleep.types import TaskRecord

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / "artifacts"

SOURCE_SPECS = [
    {
        "id": "v1-p1b-deepseek",
        "artifact": A / "v1-p1b-deepseek",
        "trace": "agent_trace.json",
        "diff": "git_diff.patch",
        "task": "shopcart percentage boundary fix",
        "tags": ["rule:check-boundaries", "rule:check-scope"],
        "outcome": "success",
    },
    {
        "id": "v1-p1c-r1",
        "artifact": A / "v1-p1c-r1",
        "trace": "agent_trace.json",
        "diff": "git_diff.patch",
        "task": "shopcart percentage boundary fix (live Web)",
        "tags": ["rule:check-boundaries", "rule:check-scope", "rule:check-review"],
        "outcome": "success",
    },
    {
        "id": "v2-p1",
        "artifact": A / "v2-p1",
        "trace": "workflow_trace.json",
        "diff": "git_diff.patch",
        "task": "warehouse multi-function boundary/type/early-return fix",
        "tags": ["rule:check-boundaries", "rule:check-types", "rule:check-early-return",
                 "rule:check-review", "rule:check-scope"],
        "outcome": "success",
    },
]


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()[:16]


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def collect() -> dict:
    sources = []
    trace_ids = []
    for spec in SOURCE_SPECS:
        art = spec["artifact"]
        trace_path = art / spec["trace"]
        diff_path = art / spec["diff"]
        trace = _read_json(trace_path)
        roles = trace.get("roles", {}) if isinstance(trace, dict) else {}
        conversation_ids = {
            k: v.get("conversation_id") for k, v in roles.items() if isinstance(v, dict)
        }
        sources.append({
            "id": spec["id"],
            "artifact_dir": str(art.relative_to(ROOT)),
            "trace_file": str(trace_path.relative_to(ROOT)),
            "trace_sha256_16": _sha(trace_path) if trace_path.exists() else None,
            "diff_file": str(diff_path.relative_to(ROOT)),
            "diff_sha256_16": _sha(diff_path) if diff_path.exists() else None,
            "task": spec["task"],
            "tags": spec["tags"],
            "outcome": spec["outcome"],
            "conversation_ids": conversation_ids,
            "event_count": len(trace.get("events", [])) if isinstance(trace, dict) and "events" in trace else None,
        })
        trace_ids.append(spec["id"])
    return {"sources": sources, "source_trace_ids": trace_ids}


def build_tasks(source: dict | None = None) -> list[TaskRecord]:
    """Train from real traces; val/test from independent fixtures only."""
    source = source or collect()
    tasks: list[TaskRecord] = []

    # Training: real traces only (never numeric variants of the held-out).
    for s in source["sources"]:
        tasks.append(TaskRecord(
            id=f"train-{s['id']}",
            project=str(ROOT),
            intent=s["task"],
            context_excerpt=f"Trace {s['trace_file']} and diff {s['diff_file']}",
            reference_kind="exact", reference="correct",
            tags=list(s["tags"]),
            source_sessions=[s["id"]],
            split="train",
            origin="real",
        ))
    # A cross-task generalisation task from the V2 multi-agent result.
    tasks.append(TaskRecord(
        id="train-v2-multi-agent-review",
        project=str(ROOT),
        intent="review a real multi-agent Coder diff and verify tests",
        context_excerpt="V2-P1 Reviewer APPROVE + Tester 8/8",
        reference_kind="none",
        tags=["rule:check-review", "rule:check-scope"],
        source_sessions=["v2-p1"],
        split="train",
        origin="real",
    ))

    # Validation: independent simple fixtures; gate only.
    for task_id, intent in (
        ("val-shopcart", "validate shopcart 0/100 boundary fix"),
        ("val-warehouse", "validate warehouse boundary/type/early-return fix"),
    ):
        tasks.append(TaskRecord(
            id=task_id, project=str(ROOT), intent=intent,
            context_excerpt="independent fixture; not used to write the skill",
            reference_kind="exact", reference="correct", tags=["rule:check-boundaries"],
            source_sessions=[], split="val", origin="real",
        ))

    # Held-out test: new independent fixtures created by DSH, never trained on.
    for task_id, intent in (
        ("test-inventory", "held-out inventory type/early-return bug"),
        ("test-orders", "held-out orders state/rounding bug"),
    ):
        tasks.append(TaskRecord(
            id=task_id, project=str(ROOT), intent=intent,
            context_excerpt="held-out fixture; no reference patch in skill",
            reference_kind="exact", reference="correct", tags=["rule:check-types", "rule:check-early-return"],
            source_sessions=[], split="test", origin="real",
        ))
    return tasks


def task_ids(tasks: list[TaskRecord], split: str) -> list[str]:
    return [t.id for t in tasks if t.split == split]
