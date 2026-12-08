"""Versioned Coder skill store.

SkillOpt-Sleep owns staging/adoption. EvoCode adds the explicit version
ledger, candidate/rejected publication rules, current pointer, and rollback.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class SkillStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.baseline = root / "baseline.md"
        self.candidates = root / "candidates"
        self.accepted = root / "accepted"
        self.rejected = root / "rejected"
        self.history_path = root / "history.json"
        self.current_path = root / "current.json"
        for d in (self.candidates, self.accepted, self.rejected):
            d.mkdir(parents=True, exist_ok=True)
        if not self.baseline.exists():
            self.baseline.write_text("# Coder Skill\n\n", encoding="utf-8")
        if not self.current_path.exists():
            self.current_path.write_text(json.dumps({"version": 0, "file": "baseline.md"}, indent=2), encoding="utf-8")
        if not self.history_path.exists():
            self.history_path.write_text("[]", encoding="utf-8")
        self.v0 = self.accepted / "v0.md"
        if not self.v0.exists():
            self.v0.write_text(self.baseline.read_text(encoding="utf-8"), encoding="utf-8")

    def _history(self) -> list[dict]:
        try:
            return json.loads(self.history_path.read_text(encoding="utf-8"))
        except Exception:
            return []

    def _write_history(self, records: list[dict]) -> None:
        self.history_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    def current(self) -> dict:
        return json.loads(self.current_path.read_text(encoding="utf-8"))

    def current_text(self) -> str:
        cur = self.current()
        if int(cur.get("version", 0)) == 0:
            return self.baseline.read_text(encoding="utf-8")
        p = self.accepted / str(cur.get("file"))
        return p.read_text(encoding="utf-8") if p.exists() else self.baseline.read_text(encoding="utf-8")

    def read(self, version: int) -> str:
        if version == 0:
            v0 = self.accepted / "v0.md"
            return v0.read_text(encoding="utf-8") if v0.exists() else self.baseline.read_text(encoding="utf-8")
        p = self.accepted / f"v{version}.md"
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def accept(self, content: str, metadata: dict[str, Any]) -> dict:
        version = int(self.current().get("version", 0)) + 1
        fname = f"v{version}.md"
        (self.accepted / fname).write_text(content, encoding="utf-8")
        meta = {
            "version": version,
            "parent_version": int(self.current().get("version", 0)),
            "file": fname,
            "content_hash": hashlib.sha256(content.encode()).hexdigest()[:16],
            "accepted": True,
            "rejection_reason": "",
            "created_at": datetime.now(timezone.utc).isoformat(),
            **metadata,
        }
        recs = self._history()
        recs.append(meta)
        self._write_history(recs)
        self.current_path.write_text(json.dumps({"version": version, "file": fname}, indent=2), encoding="utf-8")
        return meta

    def reject(self, content: str, metadata: dict[str, Any], reason: str) -> dict:
        version = int(self.current().get("version", 0)) + 1
        fname = f"v{version}.md"
        (self.rejected / fname).write_text(content, encoding="utf-8")
        meta = {
            "version": version,
            "parent_version": int(self.current().get("version", 0)),
            "file": fname,
            "content_hash": hashlib.sha256(content.encode()).hexdigest()[:16],
            "accepted": False,
            "rejection_reason": reason,
            "created_at": datetime.now(timezone.utc).isoformat(),
            **metadata,
        }
        recs = self._history()
        recs.append(meta)
        self._write_history(recs)
        return meta

    def rollback(self, to_version: int) -> dict:
        content = self.read(to_version)
        if not content:
            raise FileNotFoundError(f"version {to_version} not found")
        # Keep the live skill (used by SkillOpt-Sleep target_skill_path) in sync.
        self.baseline.write_text(content, encoding="utf-8")
        meta = {
            "version": to_version,
            "file": "baseline.md" if to_version == 0 else f"v{to_version}.md",
            "content_hash": hashlib.sha256(content.encode()).hexdigest()[:16],
            "accepted": True,
            "rollback": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self.current_path.write_text(json.dumps({"version": to_version, "file": meta["file"]}, indent=2), encoding="utf-8")
        recs = self._history()
        recs.append(meta)
        self._write_history(recs)
        return meta

    def history(self) -> list[dict]:
        return self._history()

    def candidate(self, name: str, content: str, metadata: dict[str, Any] | None = None) -> Path:
        p = self.candidates / name
        p.write_text(content, encoding="utf-8")
        if metadata is not None:
            (self.candidates / (name + ".json")).write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return p
