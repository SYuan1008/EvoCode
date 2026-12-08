"""Thin client for the official P1A Agent Server API.

This does not implement an agent loop, tool calling, Docker runtime, or
conversation manager; it only creates/sends/reads official conversations.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class AgentServerError(RuntimeError):
    pass


class RoleTimeout(AgentServerError):
    pass


class RoleRateLimited(AgentServerError):
    pass


class RoleAuthFailed(AgentServerError):
    pass


def _body_text(body: Any) -> str:
    if isinstance(body, dict):
        return json.dumps(body, ensure_ascii=False)[:1000]
    return str(body)[:1000]


def _redact(value: Any) -> Any:
    """Remove credentials from request bodies kept for audit."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if str(k).lower() in {"api_key", "authorization", "session_api_key"}:
                out[k] = "<redacted>"
            else:
                out[k] = _redact(v)
        return out
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value


class P1AClient:
    def __init__(self, base_url: str, session_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.session_key = session_key
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.requests: list[dict] = []

    def _call(self, method: str, path: str, body: Any = None, timeout: float = 300.0) -> tuple[int, Any]:
        data = json.dumps(body).encode() if body is not None else None
        try:
            parsed_body = json.loads(data) if data is not None else None
        except Exception:
            parsed_body = None
        self.requests.append({"method": method, "path": path, "body": _redact(parsed_body)})
        req = urllib.request.Request(
            self.base_url + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json", "X-Session-API-Key": self.session_key},
        )
        try:
            with self.opener.open(req, timeout=timeout) as r:
                raw = r.read().decode()
                try:
                    return r.status, json.loads(raw) if raw else None
                except json.JSONDecodeError:
                    return r.status, raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            try:
                return e.code, json.loads(raw)
            except json.JSONDecodeError:
                return e.code, raw
        except TimeoutError as e:
            raise RoleTimeout(f"request timed out after {timeout}s: {method} {path}") from e
        except urllib.error.URLError as e:
            if isinstance(getattr(e, "reason", None), TimeoutError):
                raise RoleTimeout(f"request timed out after {timeout}s: {method} {path}") from e
            raise AgentServerError(f"{method} {path}: {e}") from e

    def create(
        self,
        workspace: Path,
        model: str,
        virtual_key: str,
        tools: list[str],
        max_iterations: int,
        max_budget_per_run: float | None = None,
        timeout: float = 240.0,
    ) -> str:
        body = {
            "workspace": {"kind": "LocalWorkspace", "working_dir": str(workspace)},
            "conversation_runtime": "docker",
            "autotitle": False,
            "max_iterations": max_iterations,
            "max_budget_per_run": max_budget_per_run,
            "agent": {
                "llm": {
                    "model": model,
                    "api_key": virtual_key,
                    "base_url": "http://host.docker.internal:4001/v1",
                    "reasoning_effort": "none",
                    "native_tool_calling": True,
                    "max_output_tokens": 8192,
                    "temperature": 0,
                    "num_retries": 0,
                    "timeout": 120,
                    "drop_params": True,
                },
                "tools": [{"name": name} for name in tools],
                "include_default_tools": ["FinishTool"],
            },
            "container": {"memory": "1g", "cpus": 1, "browser": False},
        }
        st, resp = self._call("POST", "/api/conversations", body, timeout=timeout)
        if st in (401, 403):
            raise RoleAuthFailed(f"conversation create auth failed: {_body_text(resp)}")
        if st == 429:
            raise RoleRateLimited(f"conversation create rate limited: {_body_text(resp)}")
        if st not in (200, 201) or not isinstance(resp, dict) or not resp.get("id"):
            raise AgentServerError(f"conversation create failed ({st}): {_body_text(resp)}")
        return str(resp["id"])

    def send(self, conversation_id: str, text: str, timeout: float = 300.0) -> dict:
        st, resp = self._call(
            "POST",
            f"/api/conversations/{conversation_id}/events/_gateway/run",
            {"role": "user", "content": [{"type": "text", "text": text}], "run": True},
            timeout=timeout,
        )
        if st in (401, 403):
            raise RoleAuthFailed(f"run auth failed: {_body_text(resp)}")
        if st == 429:
            raise RoleRateLimited(f"run rate limited: {_body_text(resp)}")
        if st != 200:
            raise AgentServerError(f"run failed ({st}): {_body_text(resp)}")
        return resp if isinstance(resp, dict) else {"raw": resp}

    def get(self, conversation_id: str) -> dict:
        st, resp = self._call("GET", f"/api/conversations/{conversation_id}", timeout=30)
        if st != 200 or not isinstance(resp, dict):
            raise AgentServerError(f"get conversation failed ({st}): {_body_text(resp)}")
        return resp

    def events(self, conversation_id: str, limit: int = 100) -> list[dict]:
        limit = max(1, min(int(limit), 100))
        st, resp = self._call(
            "GET", f"/api/conversations/{conversation_id}/events/search?limit={limit}", timeout=60
        )
        if st != 200 or not isinstance(resp, dict):
            raise AgentServerError(f"events failed ({st}): {_body_text(resp)}")
        return list(resp.get("items") or [])

    def final_response(self, conversation_id: str) -> str:
        st, resp = self._call(
            "GET", f"/api/conversations/{conversation_id}/agent_final_response", timeout=30
        )
        if st == 200 and isinstance(resp, dict):
            return str(resp.get("response") or "")
        return ""

    def shell(self, conversation_id: str, command: str, timeout: float = 60.0) -> str:
        st, resp = self._call(
            "POST",
            f"/api/conversations/{conversation_id}/bash/execute_bash_command",
            {"command": command, "cwd": "/workspace", "timeout": int(timeout)},
            timeout=timeout + 30,
        )
        if st != 200 or not isinstance(resp, dict):
            raise AgentServerError(f"shell failed ({st}): {_body_text(resp)}")
        return str(resp.get("stdout") or "")

    def interrupt(self, conversation_id: str) -> None:
        try:
            self._call("POST", f"/api/conversations/{conversation_id}/interrupt", timeout=30)
        except AgentServerError:
            pass

    def delete(self, conversation_id: str) -> None:
        try:
            self._call("DELETE", f"/api/conversations/{conversation_id}", timeout=30)
        except AgentServerError:
            pass


class LiteLLMKeys:
    """Create short-lived model-scoped virtual keys; only the gateway holds provider keys."""

    def __init__(self, base_url: str, master_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.master_key = master_key
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.created: list[str] = []

    def _call(self, method: str, path: str, body: Any = None, timeout: float = 30.0) -> tuple[int, Any]:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            self.base_url + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.master_key}"},
        )
        try:
            with self.opener.open(req, timeout=timeout) as r:
                raw = r.read().decode()
                return r.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()
        except Exception as e:
            return "REFUSED", str(e)

    def create(self, alias: str, model: str, *, duration: str = "15m", rpm: int = 30,
               max_parallel: int = 1, max_budget: float = 1.0) -> str:
        st, resp = self._call("POST", "/key/generate", {
            "models": [model],
            "key_alias": alias,
            "duration": duration,
            "rpm_limit": rpm,
            "max_parallel_requests": max_parallel,
            "max_budget": max_budget,
        })
        if st != 200 or not isinstance(resp, dict) or not resp.get("key"):
            raise AgentServerError(f"key create failed ({st}): {_body_text(resp)}")
        key = str(resp["key"])
        self.created.append(key)
        return key

    def check(self, key: str) -> int:
        req = urllib.request.Request(
            "http://172.17.0.1:4001/v1/models",
            headers={"Authorization": f"Bearer {key}"},
        )
        try:
            with self.opener.open(req, timeout=15) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception:
            return 0

    def revoke(self, key: str) -> int:
        st, _ = self._call("POST", "/key/delete", {"keys": [key]})
        return st
