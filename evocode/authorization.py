"""Signed, expiring, one-shot local authorization for paid runs.

Security model:
- A paid run requires an authorization JSON signed with a local HMAC key.
- `authorized: true` alone is never sufficient.
- The authorization is bound to task, model, scope, call/cost/time caps, nonce,
  issue time and expiry.
- Consumption is recorded in a local state file under an exclusive file lock.
- Duplicate, expired, mismatched, tampered or unconsumed-for-this-run files are
  rejected.

This is a local guard, not a remote identity system. The HMAC key must stay
outside the repository (environment variable or a 0600 local file).
"""
from __future__ import annotations

import base64
import fcntl
import hashlib
import hmac
import json
import os
import secrets
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA = "evocode-authorization-v1"
REQUIRED = {
    "schema", "authorized", "nonce", "operator", "scope", "task", "model",
    "max_calls", "max_cost_usd", "max_seconds", "issued_at", "expires_at",
    "signature",
}
SIGNED_FIELDS = sorted(REQUIRED - {"signature"})


class AuthorizationError(RuntimeError):
    """An authorization failed validation or was already consumed."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_time(value: str) -> datetime:
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception as exc:
        raise AuthorizationError("invalid timestamp") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _canonical(payload: dict[str, Any]) -> bytes:
    body = {k: payload.get(k) for k in SIGNED_FIELDS}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _decode_key(raw: str) -> bytes:
    raw = raw.strip()
    try:
        return bytes.fromhex(raw)
    except ValueError:
        try:
            return base64.b64decode(raw, validate=True)
        except Exception as exc:
            raise AuthorizationError("authorization key must be hex or base64") from exc


def load_key(key: str | bytes | None = None, key_file: Path | None = None) -> bytes:
    if isinstance(key, bytes):
        return key
    if isinstance(key, str) and key.strip():
        return _decode_key(key)
    env = os.environ.get("EVOCODE_AUTH_KEY", "")
    if env:
        return _decode_key(env)
    path = key_file or Path(os.environ.get("EVOCODE_AUTH_KEY_FILE", ".evocode/authorization.key"))
    if not path.exists():
        raise AuthorizationError("authorization key not configured")
    mode = path.stat().st_mode & 0o777
    if mode & 0o077:
        raise AuthorizationError("authorization key file must be mode 600")
    return _decode_key(path.read_text(encoding="utf-8"))


def _sign(payload: dict[str, Any], key: bytes) -> str:
    return hmac.new(key, _canonical(payload), hashlib.sha256).hexdigest()


def issue(
    path: Path,
    *,
    operator: str,
    scope: str,
    task: str,
    model: str,
    max_calls: int,
    max_cost_usd: float,
    max_seconds: int,
    ttl_seconds: int = 1800,
    key: str | bytes | None = None,
) -> dict[str, Any]:
    """Create a signed authorization. The caller must protect the HMAC key."""
    now = _now()
    payload = {
        "schema": SCHEMA,
        "authorized": True,
        "nonce": secrets.token_hex(24),
        "operator": str(operator),
        "scope": str(scope),
        "task": str(task),
        "model": str(model),
        "max_calls": int(max_calls),
        "max_cost_usd": float(max_cost_usd),
        "max_seconds": int(max_seconds),
        "issued_at": now.isoformat(),
        "expires_at": (now + timedelta(seconds=int(ttl_seconds))).isoformat(),
    }
    if payload["max_calls"] <= 0 or payload["max_cost_usd"] <= 0 or payload["max_seconds"] <= 0:
        raise AuthorizationError("caps must be positive")
    payload["signature"] = _sign(payload, load_key(key))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.chmod(path, 0o600)
    return payload


def validate(
    path: Path,
    *,
    expected_task: str,
    expected_model: str,
    expected_scope: str,
    key: str | bytes | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    if not path.exists():
        raise AuthorizationError("authorization file missing")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise AuthorizationError("authorization JSON invalid") from exc
    if not isinstance(payload, dict) or set(payload) != REQUIRED:
        raise AuthorizationError("authorization fields invalid")
    if payload.get("schema") != SCHEMA:
        raise AuthorizationError("authorization schema mismatch")
    if payload.get("authorized") is not True:
        raise AuthorizationError("authorization is not authorized")
    if not hmac.compare_digest(str(payload.get("signature", "")), _sign(payload, load_key(key))):
        raise AuthorizationError("authorization signature invalid")
    if payload.get("task") != expected_task:
        raise AuthorizationError("authorization task mismatch")
    if payload.get("model") != expected_model:
        raise AuthorizationError("authorization model mismatch")
    if payload.get("scope") != expected_scope:
        raise AuthorizationError("authorization scope mismatch")
    for field in ("max_calls", "max_cost_usd", "max_seconds"):
        if not isinstance(payload[field], (int, float)) or payload[field] <= 0:
            raise AuthorizationError(f"{field} must be positive")
    issued = _parse_time(payload["issued_at"])
    expires = _parse_time(payload["expires_at"])
    current = now or _now()
    if issued > current + timedelta(seconds=30):
        raise AuthorizationError("authorization issued in the future")
    if expires <= current:
        raise AuthorizationError("authorization expired")
    return payload


def _load_state(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise AuthorizationError("authorization state corrupt") from exc
    if not isinstance(data, list):
        raise AuthorizationError("authorization state corrupt")
    return data


def _write_state(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(records, fh, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        os.chmod(path, 0o600)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def consume(
    path: Path,
    *,
    expected_task: str,
    expected_model: str,
    expected_scope: str,
    state_path: Path,
    consumer_id: str,
    key: str | bytes | None = None,
) -> dict[str, Any]:
    """Atomically consume an authorization exactly once."""
    payload = validate(path, expected_task=expected_task, expected_model=expected_model,
                       expected_scope=expected_scope, key=key)
    lock_path = state_path.with_suffix(state_path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        records = _load_state(state_path)
        nonce = payload["nonce"]
        if any(r.get("nonce") == nonce for r in records):
            raise AuthorizationError("authorization already consumed")
        records.append({
            "nonce": nonce,
            "consumer_id": str(consumer_id),
            "consumed_at": _now().isoformat(),
            "task": payload["task"],
            "model": payload["model"],
            "expires_at": payload["expires_at"],
            "authorization_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        })
        _write_state(state_path, records)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    return payload


def verify_consumed(
    path: Path,
    *,
    expected_task: str,
    expected_model: str,
    expected_scope: str,
    state_path: Path,
    key: str | bytes | None = None,
) -> dict[str, Any]:
    """Verify a signed authorization has already been consumed for this run.

    Used by a second stage of one authorized pipeline (e.g. reflect then
    validate) without granting a second independent run.
    """
    payload = validate(path, expected_task=expected_task, expected_model=expected_model,
                       expected_scope=expected_scope, key=key)
    records = _load_state(state_path)
    if not any(r.get("nonce") == payload["nonce"] for r in records):
        raise AuthorizationError("authorization not consumed")
    return payload
