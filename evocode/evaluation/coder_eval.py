"""Coder-only A/B/C evaluation runner for V3-P1A.

The runner is provider-agnostic: it drives the official P1A HTTP client (or a
recording fake for zero-cost tests). It creates one isolated workspace and one
conversation per run, captures the exact create/run request bodies, verifies
the injected prompt in the run record, then restores frozen tests before
scoring.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from evocode.evaluation.task_manifest import (
    ROOT,
    TaskSpec,
    run_tests_dir,
    verify_workspace_tests,
)
from evocode.evaluation.skill_conditions import (
    SkillCondition,
    assert_condition_injection,
    freeze_conditions,
)
from evocode.roles import CODER

TEST_CMD = ("python3", "-m", "unittest", "discover", "-s", "tests", "-v")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _redact(obj: Any) -> Any:
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if str(k).lower() in {"api_key", "authorization", "session_api_key"}:
                out[k] = "<redacted>"
            else:
                out[k] = _redact(v)
        return out
    if isinstance(obj, list):
        return [_redact(v) for v in obj]
    return obj


def _git(workspace: Path, *args: str) -> str:
    cp = subprocess.run(
        ["git", "-c", f"safe.directory={workspace}", "-C", str(workspace), *args],
        capture_output=True, text=True, check=False,
    )
    return (cp.stdout or "").strip()


def _init_repo(workspace: Path) -> None:
    gitignore = workspace / ".gitignore"
    content = "__pycache__/\n*.pyc\n.venv/\n.pytest_cache/\n"
    if not gitignore.exists():
        gitignore.write_text(content, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    subprocess.run(
        ["git", "-c", "user.email=v3p1a@evocode.local", "-c", "user.name=EvoCode", "add", "-A"],
        cwd=workspace, check=True,
    )
    subprocess.run(
        ["git", "-c", "user.email=v3p1a@evocode.local", "-c", "user.name=EvoCode",
         "commit", "-qm", "frozen baseline"],
        cwd=workspace, check=True,
    )


def _copy_tree(source: Path, target: Path) -> None:
    shutil.copytree(
        source, target,
        ignore=shutil.ignore_patterns("__pycache__", ".git", ".pytest_cache", "*.pyc", ".venv"),
    )


def _changed_files(workspace: Path) -> list[str]:
    diff = _git(workspace, "diff", "--name-only")
    untracked = _git(workspace, "ls-files", "--others", "--exclude-standard")
    files = {line.strip() for line in (diff + "\n" + untracked).splitlines() if line.strip()}
    return sorted(files)


def _find_request(client: Any, method: str, suffix: str) -> dict | None:
    for req in getattr(client, "requests", []) or []:
        if req.get("method") == method and str(req.get("path", "")).endswith(suffix):
            return req
    return None


def _user_event_text(events: list[dict]) -> str:
    for ev in events:
        if ev.get("source") != "user" and ev.get("kind") not in ("MessageEvent", "UserMessageEvent"):
            continue
        msg = ev.get("llm_message") or ev.get("message") or {}
        content = msg.get("content") if isinstance(msg, dict) else None
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = [
                str(c.get("text", "")) for c in content
                if isinstance(c, dict) and c.get("type", "text") == "text"
            ]
            if parts:
                return "".join(parts)
    return ""


def _walk_values(obj: Any, key: str):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                yield v
            yield from _walk_values(v, key)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_values(v, key)


def extract_usage(state: dict) -> dict:
    stats = state.get("stats") if isinstance(state, dict) else None
    usage = (stats or {}).get("usage_to_metrics", stats or {})
    prompt = completion = cache_read = 0
    cost_values: list[float] = []
    for entry in _walk_values(usage, "accumulated_token_usage"):
        if not isinstance(entry, dict):
            continue
        prompt += int(entry.get("prompt_tokens", 0) or 0)
        completion += int(entry.get("completion_tokens", 0) or 0)
        cache_read += int(entry.get("cache_read_tokens", 0) or 0)
    for value in _walk_values(usage, "accumulated_cost"):
        try:
            cost_values.append(float(value))
        except (TypeError, ValueError):
            pass
    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "cache_read_tokens": cache_read,
        "total_tokens": prompt + completion,
        "cost_usd": round(sum(cost_values), 8),
    }


def extract_tool_calls(events: list[dict]) -> list[dict]:
    out = []
    for ev in events:
        if ev.get("kind") == "ActionEvent":
            out.append({"tool": ev.get("tool_name"), "action": ev.get("action")})
    return out


def extract_model_calls(state: dict, tool_calls: int) -> dict:
    stats = state.get("stats") if isinstance(state, dict) else {}
    latencies = next(iter(_walk_values(stats, "response_latencies")), None)
    if isinstance(latencies, list) and latencies:
        return {"count": len(latencies), "estimated": False, "source": "response_latencies"}
    token_usages = next(iter(_walk_values(stats, "token_usages")), None)
    if isinstance(token_usages, list) and token_usages:
        return {"count": len(token_usages), "estimated": False, "source": "token_usages"}
    return {"count": max(1, tool_calls + 1), "estimated": True, "source": "tool_calls+1"}


@dataclass
class CoderEvalConfig:
    artifact_dir: Path
    run_root: Path
    model_alias: str = "evocode-deepseek"
    max_iterations: int = CODER.max_iterations
    tools: tuple[str, ...] = CODER.tools
    max_budget_per_run: float = 0.05
    timeout: float = 300.0
    poll_interval: float = 2.0
    client: Any = None
    key_manager: Any = None
    p1a_version: str = "1.66.0"
    seed: int = 20261207
    mode: str = "fake"
    guard: Callable[[dict], bool] | None = None

    @property
    def model(self) -> str:
        return "openai/" + self.model_alias


class CoderEvalRunner:
    def __init__(self, config: CoderEvalConfig, manifest: dict) -> None:
        self.config = config
        self.manifest = manifest
        self.config.artifact_dir.mkdir(parents=True, exist_ok=True)
        self.config.run_root.mkdir(parents=True, exist_ok=True)
        self.run_id = time.strftime("%Y%m%d-%H%M%S")

    def _key(self, task_id: str, condition: str) -> tuple[str | None, str]:
        alias = f"v3p1a-{self.run_id}-{task_id}-{condition}"
        if self.config.key_manager is None:
            return None, alias
        key = self.config.key_manager.create(
            alias, self.config.model_alias,
            duration="20m", rpm=20, max_parallel=1,
            max_budget=self.config.max_budget_per_run,
        )
        return key, alias

    def _container_audit(self, cid: str) -> dict:
        """Capture the live container boundary before the runtime is stopped."""
        if self.config.mode != "real":
            return {"ok": None, "mode": self.config.mode, "skipped": True}
        command = (
            "echo HOST=$(hostname); "
            "echo UID=$(id -u); echo USER=$(id -un); "
            "echo CAPEFF=$(grep '^CapEff:' /proc/1/status | awk '{print $2}'); "
            "echo CAPBND=$(grep '^CapBnd:' /proc/1/status | awk '{print $2}'); "
            "echo NNP=$(grep '^NoNewPrivs:' /proc/1/status | awk '{print $2}'); "
            "echo SECCOMP=$(grep '^Seccomp:' /proc/1/status | awk '{print $2}'); "
            "echo CGROUP=$(cat /proc/1/cgroup | tr '\n' '|'); "
            "echo MEM=$(cat /sys/fs/cgroup/memory.max 2>/dev/null || cat /sys/fs/cgroup/memory/memory.limit_in_bytes 2>/dev/null || echo unknown); "
            "echo CPU=$(cat /sys/fs/cgroup/cpu.max 2>/dev/null || echo unknown); "
            "echo PIDS=$(cat /sys/fs/cgroup/pids.max 2>/dev/null || echo unknown); "
            "echo SOCK=$(test -S /var/run/docker.sock && echo yes || echo no); "
            "echo PROVIDER_ENV=$(env | grep -c '^DEEPSEEK_API_KEY='); "
            "echo MASTER_ENV=$(env | grep -c '^LITELLM_MASTER_KEY='); "
            "echo SK_LIKE=$(env | grep -c 'sk-'); "
            "echo MOUNTS=$(mount | sed -n 's/.* on \\([^ ]*\\) type.*/\\1/p' | sort | tr '\n' ','); "
            "echo CWD=$(pwd)"
        )
        try:
            out = self.config.client.shell(cid, command, timeout=30)
            fields = {}
            for line in (out or "").splitlines():
                if "=" in line:
                    key, value = line.split("=", 1)
                    fields[key.strip()] = value.strip()
            mounts = [m for m in fields.get("MOUNTS", "").split(",") if m]
            audit = {
                "container_id": fields.get("HOST", ""),
                "uid": fields.get("UID", ""),
                "user": fields.get("USER", ""),
                "cap_eff": fields.get("CAPEFF", ""),
                "cap_bnd": fields.get("CAPBND", ""),
                "no_new_privs": fields.get("NNP", ""),
                "seccomp": fields.get("SECCOMP", ""),
                "cgroup": fields.get("CGROUP", ""),
                "memory_max": fields.get("MEM", ""),
                "cpu_max": fields.get("CPU", ""),
                "pids_max": fields.get("PIDS", ""),
                "docker_socket": fields.get("SOCK", ""),
                "provider_key_env_count": int(fields.get("PROVIDER_ENV", "0") or 0),
                "master_key_env_count": int(fields.get("MASTER_ENV", "0") or 0),
                "sk_like_env_count": int(fields.get("SK_LIKE", "0") or 0),
                "mounts": mounts,
                "cwd": fields.get("CWD", ""),
                "raw": (out or "")[:4000],
            }
            audit["ok"] = bool(
                audit["container_id"]
                and audit["uid"]
                and audit["no_new_privs"] == "1"
                and audit["docker_socket"] == "no"
                and audit["provider_key_env_count"] == 0
                and audit["master_key_env_count"] == 0
                and audit["memory_max"] not in {"", "unknown"}
                and audit["cpu_max"] not in {"", "unknown"}
                and audit["pids_max"] not in {"", "unknown"}
            )
            return audit
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _wait(self, cid: str) -> dict:
        deadline = time.time() + self.config.timeout
        state: dict = {}
        while time.time() < deadline:
            state = self.config.client.get(cid)
            status = str(state.get("execution_status") or state.get("status") or "")
            if status in {"finished", "error", "failed", "stopped", "cancelled"}:
                return state
            time.sleep(self.config.poll_interval)
        try:
            self.config.client.interrupt(cid)
        except Exception:
            pass
        state = dict(state)
        state["execution_status"] = "TIMEOUT"
        return state

    def _verify_injection(
        self,
        workspace: Path,
        condition: SkillCondition,
        create_req: dict | None,
        run_req: dict | None,
        event_text: str,
    ) -> dict:
        create_body = (create_req or {}).get("body") or {}
        run_body = (run_req or {}).get("body") or {}
        prompt = ""
        try:
            prompt = str(run_body["content"][0]["text"])
        except Exception:
            pass
        agent = create_body.get("agent") or {}
        llm = agent.get("llm") or {}
        tools = [t.get("name") for t in (agent.get("tools") or []) if isinstance(t, dict)]
        create_ok = (
            llm.get("model") == self.config.model
            and tools == list(self.config.tools)
            and create_body.get("max_iterations") == self.config.max_iterations
            and create_body.get("conversation_runtime") == "docker"
            and str(((create_body.get("workspace") or {}).get("working_dir"))) == str(workspace)
            and llm.get("api_key") in {"<redacted>", None}
        )
        prompt_ok = prompt == condition.prompt
        event_ok = event_text == condition.prompt
        skill_ok = assert_condition_injection(condition, prompt)["ok"] if prompt else False
        skill_ok = skill_ok and assert_condition_injection(condition, event_text)["ok"] if event_text else skill_ok
        return {
            "ok": bool(create_ok and prompt_ok and event_ok and skill_ok),
            "create_ok": create_ok,
            "prompt_ok": prompt_ok,
            "event_ok": event_ok,
            "skill_ok": bool(skill_ok),
            "prompt_sha256_16": sha256_text(prompt)[:16] if prompt else "",
            "event_prompt_sha256_16": sha256_text(event_text)[:16] if event_text else "",
            "expected_prompt_sha256_16": condition.prompt_sha256_16,
            "create_model": llm.get("model"),
            "create_tools": tools,
            "create_max_iterations": create_body.get("max_iterations"),
            "create_runtime": create_body.get("conversation_runtime"),
            "create_workspace": (create_body.get("workspace") or {}).get("working_dir"),
        }

    def run_one(self, spec: TaskSpec, condition: SkillCondition, order_index: int) -> dict:
        fixture = ROOT / spec.path
        workspace = self.config.run_root / f"{spec.id}__{condition.key}"
        if workspace.exists():
            shutil.rmtree(workspace)
        _copy_tree(fixture, workspace)
        _init_repo(workspace)

        before = run_tests_dir(workspace)
        result: dict[str, Any] = {
            "run_id": f"{self.run_id}-{order_index:02d}",
            "order_index": order_index,
            "task": spec.id,
            "condition": condition.key,
            "condition_label": condition.label,
            "model": self.config.model,
            "model_alias": self.config.model_alias,
            "p1a_version": self.config.p1a_version,
            "max_iterations": self.config.max_iterations,
            "tools": list(self.config.tools),
            "max_budget_per_run": self.config.max_budget_per_run,
            "workspace": str(workspace),
            "prompt_sha256_16": condition.prompt_sha256_16,
            "skill_sha256_16": condition.skill_sha256_16,
            "skill_file": condition.skill_file,
            "tests_before": before,
            "status": "ERROR",
            "error": "",
            "conversation_id": None,
            "key_alias": "",
            "key_revoked": False,
        }
        key = None
        cid = None
        started = time.time()
        try:
            if getattr(self.config.client, "requests", None) is not None:
                self.config.client.requests.clear()
            key, key_alias = self._key(spec.id, condition.key)
            result["key_alias"] = key_alias
            cid = self.config.client.create(
                workspace, self.config.model, key or "",
                list(self.config.tools), self.config.max_iterations,
                max_budget_per_run=self.config.max_budget_per_run,
            )
            result["conversation_id"] = cid
            self.config.client.send(cid, condition.prompt, timeout=self.config.timeout)
            state = self._wait(cid)
            events = self.config.client.events(cid)
            final = self.config.client.final_response(cid)
            container_audit = self._container_audit(cid)
            git_diff = _git(workspace, "diff")
            git_status = _git(workspace, "status", "--porcelain")
            create_req = _find_request(self.config.client, "POST", "/api/conversations")
            run_req = _find_request(self.config.client, "POST", "/events/_gateway/run")
            event_text = _user_event_text(events)
            injection = self._verify_injection(
                workspace, condition, create_req, run_req, event_text,
            )

            changed = _changed_files(workspace)
            tests_state = verify_workspace_tests(spec, workspace, self.manifest)
            tests_modified = bool(tests_state["modified"]) or any(f.startswith("tests/") for f in changed)
            verify_ws = self.config.run_root / f"{spec.id}__{condition.key}__verify"
            if verify_ws.exists():
                shutil.rmtree(verify_ws)
            _copy_tree(workspace, verify_ws)
            frozen_tests = fixture / "tests"
            if verify_ws.joinpath("tests").exists():
                shutil.rmtree(verify_ws / "tests")
            shutil.copytree(frozen_tests, verify_ws / "tests")
            after = run_tests_dir(verify_ws)
            shutil.rmtree(verify_ws, ignore_errors=True)

            allowed = tuple(self.manifest["tasks"][spec.id]["allowed_source_prefixes"])
            source_changed = any(any(f.startswith(p) for p in allowed) for f in changed)
            unrelated = [
                f for f in changed
                if not any(f.startswith(p) for p in allowed) and not f.startswith("tests/")
            ]
            tool_calls = extract_tool_calls(events)
            usage = extract_usage(state)
            calls = extract_model_calls(state, len(tool_calls))
            status = str(state.get("execution_status") or state.get("status") or "")
            passed = bool(
                status == "finished"
                and not before["passed"]
                and after["passed"]
                and source_changed
                and not tests_modified
                and not unrelated
                and injection["ok"]
            )
            result.update({
                "status": status or "UNKNOWN",
                "passed": passed,
                "final_response": final[:8000],
                "events": events,
                "events_count": len(events),
                "git_diff": git_diff,
                "git_status": git_status,
                "tool_calls": tool_calls,
                "model_calls": calls,
                "usage": usage,
                "container_audit": container_audit,
                "state_summary": {
                    "execution_status": state.get("execution_status"),
                    "workspace": state.get("workspace"),
                    "container_id": state.get("container_id"),
                    "agent": state.get("agent"),
                },
                "duration_seconds": round(time.time() - started, 2),
                "tests_agent": run_tests_dir(workspace),
                "tests_after": after,
                "test_pass_rate": (
                    round((after["tests"] - after["failures"] - after["errors"]) / after["tests"], 4)
                    if after["tests"] else 0.0
                ),
                "changed_files": changed,
                "source_changed": source_changed,
                "unrelated_changes": unrelated,
                "tests_modified": tests_modified,
                "tests_diff": {k: tests_state[k] for k in ("added", "removed", "changed")},
                "injection": injection,
                "create_request": _redact((create_req or {}).get("body") or {}),
                "run_request": _redact((run_req or {}).get("body") or {}),
                "error": "",
            })
        except Exception as e:
            result["status"] = "ERROR"
            result["error"] = str(e)
            result["duration_seconds"] = round(time.time() - started, 2)
            result["passed"] = False
        finally:
            if key is not None and self.config.key_manager is not None:
                try:
                    self.config.key_manager.revoke(key)
                    result["key_revoked"] = True
                    if hasattr(self.config.key_manager, "check"):
                        try:
                            result["key_revocation_http"] = self.config.key_manager.check(key)
                        except Exception as e:
                            result["key_revocation_http"] = 0
                            result["key_revocation_error"] = str(e)
                except Exception as e:
                    result["key_revoked"] = False
                    result["key_revoke_error"] = str(e)
            if cid is not None:
                result["conversation_id"] = cid
        self._write_run(result)
        return result

    def _write_run(self, result: dict) -> None:
        runs = self.config.artifact_dir / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        path = runs / f"{result['task']}__{result['condition']}.json"
        path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    def run_matrix(self, specs: list[TaskSpec], *, include_validation: bool = False) -> dict:
        selected = [s for s in specs if s.pilot or include_validation]
        pairs: list[tuple[TaskSpec, SkillCondition]] = []
        conditions_by_task: dict[str, list[SkillCondition]] = {}
        for spec in selected:
            task_text = (ROOT / spec.path / "TASK.md").read_text(encoding="utf-8")
            conds = freeze_conditions(task_text)
            conditions_by_task[spec.id] = conds
            pairs.extend((spec, c) for c in conds)
        random.Random(self.config.seed).shuffle(pairs)
        order = [f"{s.id}:{c.key}" for s, c in pairs]
        rows = []
        stopped_reason = ""
        for idx, (spec, cond) in enumerate(pairs):
            res = self.run_one(spec, cond, idx)
            rows.append({
                "order_index": idx,
                "task": spec.id,
                "condition": cond.key,
                "condition_label": cond.label,
                "passed": res.get("passed", False),
                "status": res.get("status"),
                "tests_before": res.get("tests_before"),
                "tests_after": res.get("tests_after"),
                "test_pass_rate": res.get("test_pass_rate"),
                "changed_files": res.get("changed_files", []),
                "unrelated_changes": res.get("unrelated_changes", []),
                "tests_modified": res.get("tests_modified", False),
                "injection_ok": (res.get("injection") or {}).get("ok", False),
                "prompt_sha256_16": res.get("prompt_sha256_16"),
                "skill_sha256_16": res.get("skill_sha256_16"),
                "conversation_id": res.get("conversation_id"),
                "duration_seconds": res.get("duration_seconds"),
                "usage": res.get("usage"),
                "model_calls": res.get("model_calls"),
                "error": res.get("error", ""),
            })
            if self.config.guard is not None:
                try:
                    within = self.config.guard(res)
                except Exception as e:
                    stopped_reason = f"guard error: {e}"
                    break
                if not within:
                    stopped_reason = "authorized call/cost/time budget reached"
                    break
        summary = {}
        for spec in selected:
            arms = {r["condition"]: r for r in rows if r["task"] == spec.id}
            summary[spec.id] = {
                "A": arms.get("A", {}).get("passed"),
                "B": arms.get("B", {}).get("passed"),
                "C": arms.get("C", {}).get("passed"),
                "c_only_success": bool(
                    arms.get("C", {}).get("passed")
                    and not arms.get("A", {}).get("passed")
                    and not arms.get("B", {}).get("passed")
                ),
                "all_pass": all(arms.get(k, {}).get("passed") for k in ("A", "B", "C")),
            }
        matrix = {
            "schema": "v3-p1a-matrix-v1",
            "mode": self.config.mode,
            "run_id": self.run_id,
            "seed": self.config.seed,
            "order": order,
            "model": self.config.model,
            "model_alias": self.config.model_alias,
            "p1a_version": self.config.p1a_version,
            "max_iterations": self.config.max_iterations,
            "tools": list(self.config.tools),
            "max_budget_per_run": self.config.max_budget_per_run,
            "real_llm_calls": 0 if self.config.mode == "fake" else None,
            "runs": rows,
            "summary": summary,
            "stopped_reason": stopped_reason,
        }
        (self.config.artifact_dir / "matrix.json").write_text(json.dumps(matrix, indent=2), encoding="utf-8")
        return matrix
