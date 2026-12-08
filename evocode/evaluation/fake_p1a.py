"""Zero-cost fake P1A client for V3-P1A runner tests.

It implements the same wire requests as P1AClient but never opens a socket.
Only condition C applies a local reference fix, so A/B fail and C passes; this
tests the matrix/scoring plumbing, not real model behavior.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from evocode.p1a import P1AClient, _redact
from evocode.evaluation.task_manifest import REFERENCE_FIXES


class FakeP1AClient(P1AClient):
    def __init__(self, fixes: dict[str, Callable[[Path], None]] | None = None) -> None:
        super().__init__("http://fake-p1a", "fake-session")
        self.fixes = dict(fixes or REFERENCE_FIXES)
        self.conversations: dict[str, dict] = {}
        self._n = 0
        self.real_http_calls = 0

    def _call(self, method: str, path: str, body: Any = None, timeout: float = 300.0):
        try:
            parsed = json.loads(json.dumps(body)) if body is not None else None
        except Exception:
            parsed = None
        self.requests.append({"method": method, "path": path, "body": _redact(parsed)})

        if method == "POST" and path == "/api/conversations":
            self._n += 1
            cid = f"fake-{self._n:02d}"
            workspace = Path(str((body or {}).get("workspace", {}).get("working_dir", "")))
            self.conversations[cid] = {"workspace": workspace, "prompt": "", "condition": ""}
            return 201, {"id": cid, "execution_status": "running"}

        if method == "POST" and path.endswith("/events/_gateway/run"):
            cid = path.split("/")[3]
            conv = self.conversations[cid]
            text = ""
            try:
                text = str(body["content"][0]["text"])
            except Exception:
                pass
            conv["prompt"] = text
            if "SKILLOPT-SLEEP:LEARNED" in text:
                condition = "C"
            elif "# Coder Skill" in text:
                condition = "B"
            else:
                condition = "A"
            conv["condition"] = condition
            if condition == "C":
                task_id = conv["workspace"].name.split("__")[0]
                fix = self.fixes.get(task_id)
                if fix is not None:
                    fix(conv["workspace"])
            return 200, {"status": "finished", "id": cid}

        if method == "GET" and "/events/search" in path:
            cid = path.split("/")[3]
            conv = self.conversations[cid]
            events = [{
                "id": f"evt-{cid}-user",
                "source": "user",
                "llm_message": {
                    "role": "user",
                    "content": [{"type": "text", "text": conv["prompt"]}],
                },
            }]
            if conv["condition"] == "C":
                events.append({
                    "kind": "ActionEvent",
                    "tool_name": "file_editor",
                    "action": {"command": "edit"},
                })
            return 200, {"items": events}

        if method == "GET" and path.endswith("/agent_final_response"):
            return 200, {"response": "fake completion"}

        if method == "GET" and path.startswith("/api/conversations/"):
            cid = path.split("/")[3]
            return 200, {
                "id": cid,
                "execution_status": "finished",
                "stats": {
                    "usage_to_metrics": {
                        "default": {
                            "accumulated_cost": 0.0,
                            "accumulated_token_usage": {
                                "model": "fake",
                                "prompt_tokens": 0,
                                "completion_tokens": 0,
                                "cache_read_tokens": 0,
                            },
                        }
                    }
                },
            }

        if method == "POST" and path.endswith("/interrupt"):
            return 200, {"ok": True}
        if method == "DELETE":
            return 200, {"ok": True}
        return 200, {}
