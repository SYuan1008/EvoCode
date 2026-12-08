"""Sequential Coder -> Reviewer -> Tester workflow over official Agent Server APIs.

V2-P1 adds strict Reviewer JSON validation with one format-repair attempt,
Tester workspace freeze/verification, and an optional real-run budget guard.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .p1a import (
    AgentServerError,
    LiteLLMKeys,
    P1AClient,
    RoleAuthFailed,
    RoleRateLimited,
    RoleTimeout,
)
from .roles import (
    CODER,
    REVIEWER,
    TESTER,
    REVIEWER_REPAIR_PROMPT,
    Role,
    coder_prompt,
    reviewer_prompt,
    tester_prompt,
)


TEST_CMD = ["python3", "-m", "unittest", "discover", "-s", "tests", "-v"]
VALID_DECISIONS = {"APPROVE", "REQUEST_CHANGES"}


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class WorkflowConfig:
    fixture: Path
    task: str
    run_root: Path
    artifact_dir: Path
    model_aliases: dict[str, str]
    key_manager: LiteLLMKeys | None = None
    adapter: Any = None
    role_timeout: float = 240.0
    coder_timeout: float = 300.0
    keep_conversations: bool = True
    scenario: str = "happy"
    key_duration: str = "15m"
    key_rpm: int = 30
    key_max_parallel: int = 1
    key_max_budget: float = 1.0
    max_budget_per_run: float | None = None
    budget_guard: Any = None


@dataclass
class RunState:
    run_id: str
    status: str = "RUNNING"
    roles: dict[str, dict] = field(default_factory=dict)
    review_rounds: list[dict] = field(default_factory=list)
    final_status: str = ""
    error: str = ""


def _run(cmd: list[str], cwd: Path, timeout: float = 60.0, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)


def _git(workspace: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-c", f"safe.directory={workspace}", "-C", str(workspace), *args],
        text=True,
    )


def _ensure_repo(workspace: Path) -> None:
    gitignore = workspace / ".gitignore"
    content = "__pycache__/\n*.pyc\n.venv/\n"
    if not gitignore.exists():
        gitignore.write_text(content, encoding="utf-8")
    elif "__pycache__" not in gitignore.read_text(encoding="utf-8", errors="ignore"):
        gitignore.write_text(gitignore.read_text(encoding="utf-8") + content, encoding="utf-8")
    if not (workspace / ".git").exists():
        _run(["git", "init", "-q"], workspace)
        _run(["git", "add", "-A"], workspace)
        _run(["git", "-c", "user.email=demo@evocode.local", "-c", "user.name=EvoCode", "commit", "-qm", "baseline"], workspace)


def _diff(workspace: Path) -> str:
    return _git(workspace, "diff")


def _status(workspace: Path) -> str:
    return _git(workspace, "status", "--porcelain")


def _changed_files(workspace: Path) -> list[str]:
    out = _git(workspace, "diff", "--name-only")
    return [line.strip() for line in out.splitlines() if line.strip()]


def _tests(workspace: Path) -> dict:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cp = _run(TEST_CMD, workspace, timeout=90, env=env)
    text = (cp.stdout or "") + (cp.stderr or "")
    passed = cp.returncode == 0 and "OK" in text
    ran = bool(re.search(r"Ran\s+\d+\s+tests?", text))
    return {
        "command": " ".join(TEST_CMD),
        "exit_code": cp.returncode,
        "output": text[-8000:],
        "passed": passed,
        "ran": ran,
    }


def _freeze(workspace: Path) -> None:
    """Defense in depth: source/tests files read-only for Reviewer/Tester copies."""
    for p in workspace.rglob("*"):
        if ".git" in p.parts or "__pycache__" in p.parts:
            continue
        if p.is_file():
            try:
                p.chmod(0o444)
            except OSError:
                pass
    for name in ("warehouse", "shopcart", "tests"):
        d = workspace / name
        if d.is_dir():
            try:
                d.chmod(0o555)
            except OSError:
                pass


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidate = fenced.group(1) if fenced else None
    if candidate is None:
        match = re.search(r"\{.*\}", text, re.S)
        candidate = match.group(0) if match else None
    if candidate is None:
        return None
    try:
        data = json.loads(candidate)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _parse_review(text: str) -> dict:
    """Strict review schema. Invalid input is never defaulted to APPROVE."""
    data = _extract_json(text)
    if data is None:
        return {"valid": False, "decision": "UNKNOWN", "issues": [], "suggested_actions": [],
                "reasoning_summary": "", "risk": "unknown", "raw": (text or "")[:2000]}
    decision = data.get("decision")
    issues = data.get("issues")
    suggested = data.get("suggested_actions")
    reasoning = data.get("reasoning_summary")
    risk = data.get("risk", "unknown")
    valid = (
        isinstance(decision, str)
        and decision.strip().upper() in VALID_DECISIONS
        and isinstance(issues, list)
        and isinstance(suggested, list)
        and isinstance(reasoning, str)
    )
    return {
        "valid": valid,
        "decision": (decision or "UNKNOWN").strip().upper() if isinstance(decision, str) else "UNKNOWN",
        "issues": issues if isinstance(issues, list) else [],
        "suggested_actions": suggested if isinstance(suggested, list) else [],
        "reasoning_summary": reasoning if isinstance(reasoning, str) else "",
        "risk": risk,
        "raw": (text or "")[:2000],
    }


def _parse_decision(text: str) -> dict:
    # Backward-compatible alias for callers that only need the decision.
    p = _parse_review(text)
    return {"decision": p["decision"], "comments": p["issues"], "risk": p["risk"]}


class P1ARoleAdapter:
    """Runs each role in its own official Docker conversation."""

    requires_keys = True

    def __init__(self, client: P1AClient, max_budget_per_run: float | None = None) -> None:
        self.client = client
        self.max_budget_per_run = max_budget_per_run

    def run_role(
        self,
        role: Role,
        workspace: Path,
        prompt: str,
        model: str,
        key: str | None,
        conversation_id: str | None = None,
        timeout: float = 300.0,
    ) -> dict:
        started = time.time()
        cid = conversation_id
        try:
            if not cid:
                cid = self.client.create(
                    workspace, model, key or "", list(role.tools), role.max_iterations,
                    max_budget_per_run=self.max_budget_per_run,
                )
            resp = self.client.send(cid, prompt, timeout=timeout)
            state = self.client.get(cid)
            events = self.client.events(cid)
            final = self.client.final_response(cid)
            try:
                diff = self.client.shell(cid, "cd /workspace && git --no-pager diff", timeout=30)
                status_text = self.client.shell(cid, "cd /workspace && git status --porcelain", timeout=30)
            except Exception:
                diff = ""
                status_text = ""
            tests = _tests(workspace)
            tool_calls = []
            for ev in events:
                if ev.get("kind") == "ActionEvent":
                    tool_calls.append({"tool": ev.get("tool_name"), "action": ev.get("action")})
            usage = (state.get("stats") or {}).get("usage_to_metrics") if isinstance(state, dict) else None
            return {
                "role": role.name, "conversation_id": cid, "model": model,
                "status": state.get("execution_status", ""), "send_status": resp.get("status"),
                "final": final, "events": events, "tool_calls": tool_calls,
                "diff": diff, "git_status": status_text, "tests": tests,
                "usage": usage, "duration": round(time.time() - started, 2), "error": "",
            }
        except RoleTimeout as e:
            if cid:
                self.client.interrupt(cid)
            return self._error(role, cid, model, started, "TIMEOUT", str(e))
        except RoleRateLimited as e:
            return self._error(role, cid, model, started, "RATE_LIMITED", str(e))
        except RoleAuthFailed as e:
            return self._error(role, cid, model, started, "AUTH_FAILED", str(e))
        except Exception as e:
            return self._error(role, cid, model, started, "ERROR", str(e))

    @staticmethod
    def _error(role: Role, cid: str | None, model: str, started: float, status: str, error: str) -> dict:
        return {
            "role": role.name, "conversation_id": cid, "model": model, "status": status,
            "send_status": status, "final": "", "events": [], "tool_calls": [], "diff": "",
            "git_status": "", "tests": {"command": "", "exit_code": None, "output": "", "passed": False, "ran": False},
            "usage": None, "duration": round(time.time() - started, 2), "error": error,
        }


class Workflow:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config
        self.artifact_dir = config.artifact_dir
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        self.run_root = config.run_root
        self.run_root.mkdir(parents=True, exist_ok=True)
        self.state = RunState(run_id=time.strftime("%Y%m%d-%H%M%S"))
        self.keys: dict[str, str] = {}

    # -- workspace ---------------------------------------------------------
    def _prepare(self) -> dict:
        coder = self.run_root / "coder"
        if coder.exists():
            shutil.rmtree(coder)
        shutil.copytree(self.config.fixture, coder)
        _ensure_repo(coder)
        before = _tests(coder)
        return {"coder_workspace": str(coder), "baseline_diff": _diff(coder), "tests_before": before}

    def _copy_candidate(self, source: Path, name: str, freeze: bool = False) -> Path:
        target = self.run_root / name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target)
        _ensure_repo(target)
        if freeze:
            _freeze(target)
        return target

    # -- keys --------------------------------------------------------------
    def _key_for(self, role: Role) -> str | None:
        if self.config.key_manager is None:
            return None
        alias = f"v2-{self.state.run_id}-{role.name}"
        key = self.config.key_manager.create(
            alias, self.config.model_aliases[role.name],
            duration=self.config.key_duration,
            rpm=self.config.key_rpm,
            max_parallel=self.config.key_max_parallel,
            max_budget=self.config.key_max_budget,
        )
        for _ in range(30):
            if self.config.key_manager.check(key) == 200:
                break
            time.sleep(0.5)
        self.keys[role.name] = key
        return key

    def _model(self, role: Role) -> str:
        return "openai/" + self.config.model_aliases[role.name]

    # -- role --------------------------------------------------------------
    def _run_role(self, role: Role, workspace: Path, prompt: str,
                  conversation_id: str | None = None, timeout: float | None = None) -> dict:
        key = self.keys.get(role.name)
        if key is None:
            key = self._key_for(role)
        result = self.config.adapter.run_role(
            role, workspace, prompt, self._model(role), key,
            conversation_id=conversation_id,
            timeout=timeout or self.config.role_timeout,
        )
        self.state.roles[role.name] = result
        if self.config.budget_guard is not None:
            try:
                within = self.config.budget_guard(result)
            except Exception as e:
                raise BudgetExceeded(f"budget guard failed: {e}") from e
            if not within:
                raise BudgetExceeded("authorized call/cost/time budget reached")
        return result

    def _review_candidate(self, candidate: Path, diff: str, test_output: str) -> tuple[dict, dict, bool]:
        prompt = reviewer_prompt(self.config.task, str(self.config.fixture), diff, test_output)
        res = self._run_role(REVIEWER, candidate, prompt)
        parsed = _parse_review(res.get("final", ""))
        repair = False
        if not parsed["valid"]:
            res = self._run_role(
                REVIEWER, candidate, REVIEWER_REPAIR_PROMPT,
                conversation_id=res.get("conversation_id"),
            )
            parsed = _parse_review(res.get("final", ""))
            repair = True
        return res, parsed, repair

    # -- report ------------------------------------------------------------
    def _save_state(self) -> None:
        (self.run_root / "state.json").write_text(json.dumps(self.state.__dict__, indent=2), encoding="utf-8")

    def _save_artifacts(self, manifest: dict) -> None:
        role_records = {}
        for name, rec in self.state.roles.items():
            role_records[name] = {
                "conversation_id": rec.get("conversation_id"),
                "model": rec.get("model"),
                "status": rec.get("status"),
                "final": rec.get("final"),
                "tool_calls": rec.get("tool_calls"),
                "diff": rec.get("diff"),
                "tests": rec.get("tests"),
                "usage": rec.get("usage"),
                "duration": rec.get("duration"),
                "error": rec.get("error"),
                "events": rec.get("events"),
            }
        trace = {
            "run_id": self.state.run_id,
            "status": self.state.final_status,
            "task": self.config.task,
            "fixture": str(self.config.fixture),
            "real_llm_aliases": self.config.model_aliases,
            "roles": role_records,
            "review_rounds": self.state.review_rounds,
            "manifest": manifest,
        }
        (self.artifact_dir / "workflow_trace.json").write_text(json.dumps(trace, indent=2), encoding="utf-8")
        review = {
            "decisions": [r.get("decision") for r in self.state.review_rounds],
            "rounds": self.state.review_rounds,
            "final_decision": self.state.review_rounds[-1].get("decision") if self.state.review_rounds else None,
        }
        (self.artifact_dir / "review_report.json").write_text(json.dumps(review, indent=2), encoding="utf-8")
        tester = self.state.roles.get("tester", {})
        test_report = {
            "tests_before": manifest.get("tests_before"),
            "tester_tests": manifest.get("tester_tests"),
            "workflow_verification": manifest.get("workflow_verification"),
            "tests_after": manifest.get("tests_after"),
            "tester_ran_tests": manifest.get("tester_ran_tests", False),
            "tester_modified_workspace": manifest.get("tester_modified_workspace", False),
            "changed_files": manifest.get("changed_files", []),
            "tests_modified": manifest.get("tests_modified", False),
            "status": "PASS" if (manifest.get("tests_after") or {}).get("passed") else "FAIL",
        }
        (self.artifact_dir / "test_report.json").write_text(json.dumps(test_report, indent=2), encoding="utf-8")
        real = any(str(a).startswith("evocode-") for a in self.config.model_aliases.values())
        security = {
            "runtime": "official P1A Docker conversation runtime",
            "roles_have_separate_conversations": True,
            "role_tools": {r.name: list(r.tools) for r in (CODER, REVIEWER, TESTER)},
            "provider_key_in_conversation": False,
            "real_llm_aliases": self.config.model_aliases,
            "real_run": real,
            "fixture_golden_untouched": True,
            "conversation_containers": "managed by P1A; no V1 conversation deleted",
        }
        (self.artifact_dir / "security_check.json").write_text(json.dumps(security, indent=2), encoding="utf-8")
        (self.artifact_dir / "report.md").write_text(self._markdown(manifest, role_records), encoding="utf-8")
        (self.artifact_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    def _markdown(self, manifest: dict, role_records: dict) -> str:
        lines = [
            "# EvoCode V2 Multi-Agent Workflow Run",
            "",
            f"- Run: `{self.state.run_id}`",
            f"- Final status: **{self.state.final_status}**",
            f"- Fixture: `{manifest.get('fixture')}`",
            f"- Coder: {role_records.get('coder', {}).get('conversation_id')}",
            f"- Reviewer: {role_records.get('reviewer', {}).get('conversation_id')}",
            f"- Tester: {role_records.get('tester', {}).get('conversation_id')}",
            "",
            "## Review",
            "",
            f"Final decision: **{manifest.get('review_decision')}**",
            "",
            "## Tests",
            "",
            f"Before: exit {manifest.get('tests_before', {}).get('exit_code')}, passed={manifest.get('tests_before', {}).get('passed')}",
            f"Tester: passed={(manifest.get('tester_tests') or {}).get('passed')}",
            f"Workflow verification: passed={(manifest.get('workflow_verification') or {}).get('passed')}",
            "",
            "## Coder diff",
            "",
            "```diff",
            (role_records.get("coder", {}).get("diff") or "")[:12000],
            "```",
            "",
            "## Changed files",
            "",
            "\n".join(f"- `{f}`" for f in manifest.get("changed_files", [])),
            "",
        ]
        return "\n".join(lines)

    # -- main --------------------------------------------------------------
    def run(self, resume: bool = False, stop_after: str | None = None,
            existing_state: dict | None = None) -> dict:
        manifest = {
            "run_id": self.state.run_id,
            "fixture": str(self.config.fixture),
            "task": self.config.task,
            "model_aliases": self.config.model_aliases,
            "adapter": type(self.config.adapter).__name__,
            "real_llm_calls": 0,
        }
        try:
            if resume and existing_state:
                self.state = RunState(**existing_state)
                coder = self.run_root / "coder"
                before = _tests(coder)
                manifest.update({"coder_workspace": str(coder), "tests_before": before, "resumed": True})
            else:
                prep = self._prepare()
                manifest.update(prep)

            if not self.state.roles.get("coder"):
                coder = self.run_root / "coder"
                res = self._run_role(
                    CODER, coder,
                    coder_prompt(self.config.task, str(self.config.fixture)),
                    timeout=self.config.coder_timeout,
                )
                self.state.roles["coder"] = res
                self._save_state()
                if res["status"] not in ("finished",) and not res.get("final"):
                    self.state.final_status = res["status"] if res["status"] in ("TIMEOUT", "RATE_LIMITED", "AUTH_FAILED") else "FAIL"
                    self.state.error = res.get("error", "")
                    manifest.update({"status": self.state.final_status, "error": self.state.error})
                    self._save_artifacts(manifest)
                    return manifest
            else:
                coder = self.run_root / "coder"
            if stop_after == "coder":
                self.state.final_status = "STOPPED_AFTER_CODER"
                manifest.update({"status": self.state.final_status})
                self._save_state()
                return manifest

            coder_result = self.state.roles["coder"]
            candidate = self._copy_candidate(coder, "reviewer", freeze=True)
            reviewer_before_diff = _diff(candidate)
            reviewer_before_status = _status(candidate)
            review_res, review_parsed, repair1 = self._review_candidate(
                candidate, coder_result.get("diff", ""),
                (coder_result.get("tests") or {}).get("output", ""),
            )
            reviewer_after_diff = _diff(candidate)
            reviewer_after_status = _status(candidate)
            reviewer_violation = (
                reviewer_after_diff != reviewer_before_diff
                or reviewer_after_status != reviewer_before_status
            )
            round1 = {
                "round": 1,
                "decision": review_parsed.get("decision"),
                "valid": review_parsed.get("valid"),
                "format_repair": repair1,
                "issues": review_parsed.get("issues"),
                "suggested_actions": review_parsed.get("suggested_actions"),
                "reasoning_summary": review_parsed.get("reasoning_summary"),
                "risk": review_parsed.get("risk"),
                "reviewer_conversation_id": review_res.get("conversation_id"),
                "reviewer_modified_workspace": reviewer_violation,
            }
            self.state.review_rounds.append(round1)
            self._save_state()
            round2_violation = False

            if not review_parsed.get("valid"):
                self.state.final_status = "REVIEW_FORMAT_FAILED"
                self.state.error = "Reviewer did not return a valid review JSON after one repair attempt"
                manifest.update({
                    "status": self.state.final_status,
                    "error": self.state.error,
                    "review_decision": "UNKNOWN",
                    "review_format_failed": True,
                    "tests_before": manifest.get("tests_before"),
                    "changed_files": _changed_files(coder),
                })
                self._save_artifacts(manifest)
                return manifest

            if reviewer_violation:
                self.state.final_status = "FAIL"
                self.state.error = "reviewer modified the candidate workspace"
                manifest.update({
                    "status": "FAIL", "error": self.state.error,
                    "review_decision": review_parsed.get("decision"),
                    "tests_before": manifest.get("tests_before"),
                    "changed_files": _changed_files(coder),
                })
                self._save_artifacts(manifest)
                return manifest

            if review_parsed.get("decision") == "REQUEST_CHANGES":
                feedback = {
                    "decision": "REQUEST_CHANGES",
                    "issues": review_parsed.get("issues", []),
                    "reasoning_summary": review_parsed.get("reasoning_summary", ""),
                    "suggested_actions": review_parsed.get("suggested_actions", []),
                    "risk": review_parsed.get("risk"),
                }
                rework = self._run_role(
                    CODER, coder,
                    "REVIEW_FEEDBACK\n" + json.dumps(feedback, ensure_ascii=False) +
                    "\nApply the review feedback, rerun the tests, and report the result.",
                    conversation_id=coder_result.get("conversation_id"),
                    timeout=self.config.coder_timeout,
                )
                self.state.roles["coder_rework"] = rework
                self._save_state()
                if rework.get("status") not in ("finished",) and not rework.get("final"):
                    self.state.final_status = "FAIL"
                    self.state.error = rework.get("error", "coder rework failed")
                    manifest.update({
                        "status": "FAIL", "error": self.state.error,
                        "review_decision": "REQUEST_CHANGES",
                        "tests_before": manifest.get("tests_before"),
                        "tester_tests": rework.get("tests"),
                        "workflow_verification": rework.get("tests"),
                        "tests_after": rework.get("tests"),
                        "tests_passed": (rework.get("tests") or {}).get("passed", False),
                        "changed_files": _changed_files(coder),
                        "tests_modified": any(f.startswith("tests/") for f in _changed_files(coder)),
                        "tester_ran_tests": False,
                        "tester_modified_workspace": False,
                    })
                    self._save_artifacts(manifest)
                    return manifest
                candidate2 = self._copy_candidate(coder, "reviewer2", freeze=True)
                reviewer2_before_diff = _diff(candidate2)
                reviewer2_before_status = _status(candidate2)
                review2, parsed2, repair2 = self._review_candidate(
                    candidate2, rework.get("diff", ""),
                    (rework.get("tests") or {}).get("output", ""),
                )
                r2_violation = (
                    _diff(candidate2) != reviewer2_before_diff
                    or _status(candidate2) != reviewer2_before_status
                )
                round2 = {
                    "round": 2,
                    "decision": parsed2.get("decision"),
                    "valid": parsed2.get("valid"),
                    "format_repair": repair2,
                    "issues": parsed2.get("issues"),
                    "suggested_actions": parsed2.get("suggested_actions"),
                    "reasoning_summary": parsed2.get("reasoning_summary"),
                    "risk": parsed2.get("risk"),
                    "reviewer_conversation_id": review2.get("conversation_id"),
                    "reviewer_modified_workspace": r2_violation,
                }
                self.state.review_rounds.append(round2)
                round2_violation = r2_violation
                self._save_state()
                if not parsed2.get("valid"):
                    self.state.final_status = "REVIEW_FORMAT_FAILED"
                    self.state.error = "second Reviewer did not return valid review JSON"
                    manifest.update({"status": self.state.final_status, "error": self.state.error,
                                     "review_decision": "UNKNOWN", "review_format_failed": True})
                    self._save_artifacts(manifest)
                    return manifest
                if r2_violation:
                    self.state.final_status = "FAIL"
                    self.state.error = "second reviewer modified the candidate workspace"
                    manifest.update({"status": "FAIL", "error": self.state.error,
                                     "review_decision": parsed2.get("decision")})
                    self._save_artifacts(manifest)
                    return manifest
                final_candidate = coder
                final_decision = parsed2.get("decision")
            else:
                final_candidate = coder
                final_decision = review_parsed.get("decision")

            tester_ws = self._copy_candidate(final_candidate, "tester", freeze=True)
            tester_before_diff = _diff(tester_ws)
            tester_before_status = _status(tester_ws)
            tester_res = self._run_role(TESTER, tester_ws, tester_prompt(self.config.task, str(self.config.fixture)))
            self.state.roles["tester"] = tester_res
            tester_after_diff = _diff(tester_ws)
            tester_after_status = _status(tester_ws)
            tester_modified = (
                tester_after_diff != tester_before_diff
                or tester_after_status != tester_before_status
            )
            self._save_state()
            tester_tests = tester_res.get("tests") or _tests(tester_ws)
            verify_ws = self._copy_candidate(final_candidate, "verify", freeze=True)
            verification_tests = _tests(verify_ws)
            tests_after = verification_tests
            tester_ran_tests = any(
                "unittest" in str((tc.get("action") or {}).get("command", ""))
                or "pytest" in str((tc.get("action") or {}).get("command", ""))
                for tc in (tester_res.get("tool_calls") or [])
            )
            changed = _changed_files(final_candidate)
            tests_modified = any(f.startswith("tests/") for f in changed)
            coder_changed = changed
            source_ok = bool(coder_changed) and not tests_modified and all(
                f.endswith(".py") and not f.startswith("tests/") for f in coder_changed
            )
            passed = (
                final_decision == "APPROVE"
                and bool(verification_tests.get("passed"))
                and bool(tester_tests.get("passed"))
                and tester_ran_tests
                and not tester_modified
                and source_ok
                and not tests_modified
                and not reviewer_violation
                and not round2_violation
            )
            self.state.final_status = "PASS" if passed else "FAIL"
            manifest.update({
                "status": self.state.final_status,
                "review_decision": final_decision,
                "review_rounds": len(self.state.review_rounds),
                "tests_before": manifest.get("tests_before"),
                "tester_tests": tester_tests,
                "workflow_verification": verification_tests,
                "tests_after": tests_after,
                "tests_passed": bool(verification_tests.get("passed")),
                "tester_ran_tests": tester_ran_tests,
                "tester_modified_workspace": tester_modified,
                "changed_files": coder_changed,
                "tests_modified": tests_modified,
                "source_ok": source_ok,
                "reviewer_modified_workspace": reviewer_violation or round2_violation,
                "coder_diff": (self.state.roles.get("coder_rework") or coder_result).get("diff", ""),
                "tester_conversation_id": tester_res.get("conversation_id"),
            })
            self._save_artifacts(manifest)
            return manifest
        except BudgetExceeded as e:
            self.state.final_status = "BUDGET_EXCEEDED"
            self.state.error = str(e)
            manifest.update({"status": "BUDGET_EXCEEDED", "error": str(e)})
            self._save_artifacts(manifest)
            return manifest
        except RoleTimeout as e:
            self.state.final_status = "TIMEOUT"
            self.state.error = str(e)
            manifest.update({"status": "TIMEOUT", "error": str(e)})
            self._save_artifacts(manifest)
            return manifest
        except RoleRateLimited as e:
            self.state.final_status = "RATE_LIMITED"
            self.state.error = str(e)
            manifest.update({"status": "RATE_LIMITED", "error": str(e)})
            self._save_artifacts(manifest)
            return manifest
        except RoleAuthFailed as e:
            self.state.final_status = "AUTH_FAILED"
            self.state.error = str(e)
            manifest.update({"status": "AUTH_FAILED", "error": str(e)})
            self._save_artifacts(manifest)
            return manifest
        except Exception as e:
            self.state.final_status = "FAIL"
            self.state.error = str(e)
            manifest.update({"status": "FAIL", "error": str(e)})
            self._save_artifacts(manifest)
            return manifest
        finally:
            if self.config.key_manager is not None:
                for key in list(self.keys.values()):
                    try:
                        self.config.key_manager.revoke(key)
                    except Exception:
                        pass
