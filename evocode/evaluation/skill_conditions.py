"""Frozen A/B/C Coder skill conditions for V3-P1A.

No model is called here. Each condition contains the exact prompt that will be
sent to the Coder, plus content hashes. A has no skill; B and C differ only by
the explicit skill block.
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from pathlib import Path

from evocode.roles import CODER, coder_prompt

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SKILL_DIR = ROOT / "skills" / "coder"
SKILL_HEADER = "\n## Learned Coder Skill (validated, injected from skills/coder)\n"
CONDITION_KEYS = ("A", "B", "C")
LABELS = {
    "A": "No Skill",
    "B": "Baseline Skill v0",
    "C": "Mock-Optimized Skill v1",
}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _skill_file(condition: str, skill_dir: Path) -> Path | None:
    if condition == "A":
        return None
    if condition == "B":
        return skill_dir / "accepted" / "v0.md"
    if condition == "C":
        return skill_dir / "accepted" / "v1.md"
    raise ValueError(f"unknown condition: {condition}")


def skill_block(skill_text: str) -> str:
    return f"{SKILL_HEADER}{skill_text}\n"


@dataclass(frozen=True)
class SkillCondition:
    key: str
    label: str
    skill_file: str
    has_skill: bool
    skill_sha256: str
    skill_sha256_16: str
    prompt: str
    prompt_sha256: str
    prompt_sha256_16: str
    skill_block_sha256_16: str

    def to_dict(self, include_prompt: bool = False) -> dict:
        data = asdict(self)
        if not include_prompt:
            data.pop("prompt", None)
        return data


def freeze_conditions(
    task_text: str,
    *,
    skill_dir: Path = DEFAULT_SKILL_DIR,
    repo_label: str = "/workspace",
) -> list[SkillCondition]:
    """Build and self-check the three prompts for one frozen task."""
    skills: dict[str, str] = {"A": ""}
    files: dict[str, Path | None] = {"A": None}
    for key in ("B", "C"):
        path = _skill_file(key, skill_dir)
        assert path is not None
        skills[key] = path.read_text(encoding="utf-8")
        files[key] = path

    prompt_a = coder_prompt(task_text, repo_label, skill="")
    # A must not implicitly read current.json or any learned block.
    assert "SKILLOPT-SLEEP" not in prompt_a
    assert "## Learned Coder Skill" not in prompt_a
    assert "Audit early returns" not in prompt_a
    for key in ("B", "C"):
        assert skills[key].strip() not in prompt_a

    out: list[SkillCondition] = []
    for key in CONDITION_KEYS:
        raw = skills[key]
        prompt_text = raw.strip()
        prompt = coder_prompt(task_text, repo_label, skill=prompt_text)
        block = skill_block(prompt_text) if key != "A" else ""
        if key == "A":
            assert prompt == prompt_a
        else:
            assert block in prompt
            assert prompt.replace(block, "") == prompt_a, f"{key} prompt differs outside skill block"
            assert prompt_text in prompt
        out.append(SkillCondition(
            key=key,
            label=LABELS[key],
            skill_file=str(files[key].relative_to(ROOT)) if files[key] else "",
            has_skill=key != "A",
            skill_sha256=sha256_text(raw),
            skill_sha256_16=sha256_text(raw)[:16],
            prompt=prompt,
            prompt_sha256=sha256_text(prompt),
            prompt_sha256_16=sha256_text(prompt)[:16],
            skill_block_sha256_16=sha256_text(block)[:16] if block else "",
        ))
    return out


def condition_from_skill(
    key: str,
    label: str,
    task_text: str,
    skill_text: str,
    *,
    skill_file: str = "",
    repo_label: str = "/workspace",
) -> SkillCondition:
    """Build a frozen condition for an arbitrary candidate skill (V3-P2B)."""
    prompt_text = skill_text.strip()
    if not prompt_text:
        raise ValueError("candidate skill must not be empty")
    prompt = coder_prompt(task_text, repo_label, skill=prompt_text)
    block = skill_block(prompt_text)
    assert block in prompt
    return SkillCondition(
        key=key,
        label=label,
        skill_file=skill_file,
        has_skill=True,
        skill_sha256=sha256_text(skill_text),
        skill_sha256_16=sha256_text(skill_text)[:16],
        prompt=prompt,
        prompt_sha256=sha256_text(prompt),
        prompt_sha256_16=sha256_text(prompt)[:16],
        skill_block_sha256_16=sha256_text(block)[:16],
    )


def base_prompt(condition: SkillCondition) -> str:
    if not condition.has_skill:
        return condition.prompt
    return condition.prompt.replace(skill_block_from_condition(condition), "")


def skill_block_from_condition(condition: SkillCondition) -> str:
    if not condition.has_skill:
        return ""
    # The skill text is recoverable from the prompt between the header and the
    # final newline before the rules section.
    start = condition.prompt.index(SKILL_HEADER) + len(SKILL_HEADER)
    end = condition.prompt.index("\n\nRules:", start)
    return condition.prompt[condition.prompt.index(SKILL_HEADER):end + 1]


def assert_condition_injection(condition: SkillCondition, prompt: str) -> dict:
    """Verify a prompt (or a run-record prompt) carries exactly the intended skill."""
    ok = prompt == condition.prompt
    has_marker = "## Learned Coder Skill" in prompt
    has_learned_marker = "SKILLOPT-SLEEP" in prompt
    if condition.key == "A":
        ok = ok and not has_marker and not has_learned_marker
        ok = ok and "# Coder Skill" not in prompt
    else:
        block = skill_block_from_condition(condition)
        ok = ok and has_marker and block in prompt and sha256_text(block)[:16] == condition.skill_block_sha256_16
    return {
        "ok": ok,
        "condition": condition.key,
        "prompt_sha256_16": sha256_text(prompt)[:16],
        "expected_prompt_sha256_16": condition.prompt_sha256_16,
        "has_skill_marker": has_marker,
        "has_learned_marker": has_learned_marker,
    }


def conditions_payload(conditions: list[SkillCondition], *, include_prompt: bool = True) -> dict:
    return {
        "schema": "v3-p1a-conditions-v1",
        "repo_label": "/workspace",
        "model": "openai/evocode-deepseek",
        "tools": list(CODER.tools),
        "max_iterations": CODER.max_iterations,
        "conditions": [c.to_dict(include_prompt=include_prompt) for c in conditions],
    }
