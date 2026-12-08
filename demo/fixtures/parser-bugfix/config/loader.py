"""Config loader with deliberately buggy environment overrides."""
from __future__ import annotations

import copy

from config.parser import parse

DEFAULTS: dict = {
    "db": {"host": "localhost", "port": 5432},
    "app": {"debug": False},
}


def _merge(base: dict, override: dict) -> dict:
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
    return base


def _coerce(current, value: str):
    if isinstance(current, bool):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    if isinstance(current, int) and not isinstance(current, bool):
        return int(value)
    return value


def load(text: str, env: dict[str, str] | None = None) -> tuple[dict, list[dict]]:
    parsed, errors = parse(text)
    merged = _merge(copy.deepcopy(DEFAULTS), parsed)
    for key, value in (env or {}).items():
        if not key.startswith("APP_"):
            continue
        # BUG: APP_DB__HOST becomes a flat key instead of db.host.
        flat = key[4:].lower()
        merged[flat] = value
    return merged, errors
