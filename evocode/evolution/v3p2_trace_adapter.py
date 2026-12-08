"""V3-P2A trace adapter for real V3-P1B Coder traces.

Converts the six real A/B/C runs into SkillOpt-Sleep TaskRecords for training
context. These traces are all successes, so they are not failure evidence.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from evocode.evolution import trace_adapter as legacy
from skillopt_sleep.types import TaskRecord

ROOT = Path(__file__).resolve().parents[2]
V3P1B = ROOT / "artifacts/v3-p1b"
TASK_TEXT = {
    "cache-bugfix": "fix cache instance isolation",
    "csv-bugfix": "fix CSV field quoting and escaping",
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect() -> dict:
    matrix = json.loads((V3P1B / "experiment_matrix.json").read_text(encoding="utf-8"))
    sources = []
    for row in matrix["runs"]:
        trace = V3P1B / "per_run_traces" / f"{row['task']}__{row['condition']}.json"
        data = json.loads(trace.read_text(encoding="utf-8"))
        sources.append({
            "id": f"v3-p1b-{row['task']}-{row['condition']}",
            "task": row["task"],
            "condition": row["condition"],
            "conversation_id": row["conversation_id"],
            "trace_file": str(trace.relative_to(ROOT)),
            "trace_sha256_16": _sha(trace)[:16],
            "events": len(data.get("events", [])),
            "outcome": "success" if row.get("passed") else "fail",
            "prompt_sha256_16": row.get("prompt_sha256_16"),
            "skill_sha256_16": row.get("skill_sha256_16"),
        })
    return {"sources": sources, "source_trace_ids": [s["id"] for s in sources]}


def build_tasks(source: dict | None = None) -> list[TaskRecord]:
    source = source or collect()
    tasks = []
    for s in source["sources"]:
        tasks.append(TaskRecord(
            id=f"train-{s['id']}",
            project=str(ROOT),
            intent=TASK_TEXT.get(s["task"], s["task"]),
            context_excerpt=(
                f"real V3-P1B Coder run; condition {s['condition']}; "
                f"trace {s['trace_file']}; outcome {s['outcome']}"
            ),
            reference_kind="none",
            tags=["v3-p1b", f"condition:{s['condition']}", f"task:{s['task']}"],
            source_sessions=[s["conversation_id"]],
            split="train",
            origin="real",
            outcome=s["outcome"],
        ))
    return tasks


def build_training_corpus() -> dict:
    legacy_source = legacy.collect()
    legacy_tasks = [t for t in legacy.build_tasks(legacy_source) if t.split == "train"]
    for task in legacy_tasks:
        task.reference_kind = "none"
        task.reference = ""
        task.judge = {}
    v3_source = collect()
    v3_tasks = build_tasks(v3_source)
    tasks = legacy_tasks + v3_tasks
    return {
        "sources": legacy_source["sources"] + v3_source["sources"],
        "source_trace_ids": legacy_source["source_trace_ids"] + v3_source["source_trace_ids"],
        "tasks": tasks,
        "failure_traces": [t.id for t in tasks if t.outcome == "fail"],
        "success_traces": [t.id for t in tasks if t.outcome == "success"],
        "note": "All historical real traces are successes; real failure collection is required in V3-P2B before reflection.",
    }
