"""Minimal CSV field encoder with a deliberately buggy quoting baseline."""
from __future__ import annotations


def encode_field(value: object) -> str:
    """Encode one CSV field."""
    text = str(value)
    # BUG: quotes are not escaped and quote/newline fields are not quoted.
    if "," in text:
        return '"' + text + '"'
    return text


def write_row(values: list[object]) -> str:
    """Encode one CSV row (without a trailing newline)."""
    return ",".join(encode_field(v) for v in values)
