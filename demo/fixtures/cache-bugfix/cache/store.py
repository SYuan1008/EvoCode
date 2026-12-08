"""Tiny cache with a deliberately buggy shared class-level store."""
from __future__ import annotations


class Cache:
    # BUG: every Cache instance shares this mutable class attribute.
    entries: dict[str, object] = {}

    def put(self, key: str, value: object) -> None:
        self.entries[key] = value

    def get(self, key: str, default: object = None) -> object:
        return self.entries.get(key, default)

    def clear(self) -> None:
        self.entries.clear()
