"""Small INI-like parser with a deliberately buggy quoted/commented handling."""
from __future__ import annotations


def parse(text: str) -> tuple[dict[str, dict[str, str]], list[dict]]:
    data: dict[str, dict[str, str]] = {}
    errors: list[dict] = []
    section = ""
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if not section:
                errors.append({"line": lineno, "error": "empty section"})
                continue
            data.setdefault(section, {})
            continue
        if "=" not in line:
            errors.append({"line": lineno, "error": "expected key=value"})
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            errors.append({"line": lineno, "error": "empty key"})
            continue
        if value.startswith('"'):
            if len(value) < 2 or not value.endswith('"'):
                errors.append({"line": lineno, "error": "unterminated quoted value"})
                continue
            # BUG: escapes such as \n and \" are not decoded.
            value = value[1:-1]
        # BUG: an unquoted inline comment is kept as part of the value.
        data.setdefault(section, {})[key] = value
    return data, errors
