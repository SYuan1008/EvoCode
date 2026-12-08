"""Role definitions for the sequential Coder -> Reviewer -> Tester workflow."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Role:
    name: str
    tools: tuple[str, ...]
    max_iterations: int
    description: str


CODER = Role(
    "coder",
    ("terminal", "file_editor"),
    12,
    "Read the repository, fix the task, run tests, and report the diff. "
    "Coder is the only role with file-editor write access.",
)
REVIEWER = Role(
    "reviewer",
    ("terminal",),
    8,
    "Read-only review of the Coder candidate. Never edit files. "
    "Return a strict JSON review decision.",
)
TESTER = Role(
    "tester",
    ("terminal",),
    8,
    "Run the real test suite on the frozen candidate. Never edit tests or source. "
    "The workflow uses the actual command output, not the model's claim.",
)
ROLES = {r.name: r for r in (CODER, REVIEWER, TESTER)}

CODER_SKILL_PATH = Path(__file__).resolve().parents[1] / "skills" / "coder"


def load_coder_skill() -> str:
    root = CODER_SKILL_PATH
    try:
        current = json.loads((root / "current.json").read_text(encoding="utf-8"))
        version = int(current.get("version", 0))
        if version == 0:
            return (root / "accepted" / "v0.md").read_text(encoding="utf-8")
        return (root / "accepted" / str(current.get("file"))).read_text(encoding="utf-8")
    except Exception:
        try:
            return (root / "baseline.md").read_text(encoding="utf-8")
        except Exception:
            return ""


def coder_prompt(task: str, fixture: str, skill: str | None = None) -> str:
    skill = load_coder_skill() if skill is None else skill
    skill_block = ""
    if skill.strip():
        skill_block = (
            "\n## Learned Coder Skill (validated, injected from skills/coder)\n"
            + skill.strip()
            + "\n"
        )
    return f"""You are the **Coder** in a sequential engineering workflow.

Repository: {fixture}
Working directory: /workspace

Task:
{task}
{skill_block}
Rules:
- Read the repository first.
- Modify source only; do not modify tests.
- Do not add runtime dependencies.
- Run the complete test suite after editing.
- Finish with a short report of changed files and test results.
"""


def reviewer_prompt(task: str, fixture: str, diff: str, test_output: str) -> str:
    return f"""You are the **Reviewer**. You are read-only.

Repository: {fixture}
Task:
{task}

Coder diff:
```diff
{diff}
```

Latest test output:
```
{test_output}
```

Review independently:
- Does the candidate satisfy every requested boundary?
- Is the diff focused; are tests untouched?
- Any regression risk or missing case?

Do not edit files. Return exactly one JSON object and no prose outside it:
{{
  "decision": "APPROVE",
  "issues": [
    {{
      "severity": "low",
      "summary": "short concrete finding",
      "file": "relative/path.py",
      "line": null,
      "suggested_action": "specific action"
    }}
  ],
  "reasoning_summary": "why this decision follows from the diff and test output",
  "suggested_actions": ["specific action"],
  "risk": "low"
}}

Rules:
- `decision` must be exactly "APPROVE" or "REQUEST_CHANGES".
- `issues` and `suggested_actions` must be arrays.
- Use REQUEST_CHANGES if tests fail or a boundary/regression is not handled.
- Do not approve merely because the Coder claims success.
"""


REVIEWER_REPAIR_PROMPT = """FORMAT_REPAIR.

Your previous response was not a valid review JSON object. Do not edit files.
Return only one JSON object with exactly this shape:
{
  "decision": "APPROVE | REQUEST_CHANGES",
  "issues": [{"severity": "low|medium|high", "summary": "...", "file": "...", "line": null, "suggested_action": "..."}],
  "reasoning_summary": "...",
  "suggested_actions": ["..."],
  "risk": "low|medium|high"
}
`decision` must be exactly APPROVE or REQUEST_CHANGES. Do not default to
APPROVE. Do not include Markdown fences or prose outside the JSON.
"""


def tester_prompt(task: str, fixture: str) -> str:
    return f"""You are the **Tester**. You are read-only for tests and source.

Repository: {fixture}
Working directory: /workspace
Task:
{task}

Run the complete deterministic test suite with a terminal command.
Do not modify tests, source, or test configuration.
Report what command you ran and whether it passed.
The orchestrator independently verifies the actual command output.
"""
