"""Interval planner with a deliberately buggy cache and merge boundary."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Interval:
    start: int
    end: int

    def __post_init__(self) -> None:
        if isinstance(self.start, bool) or not isinstance(self.start, int):
            raise TypeError("start must be an int")
        if isinstance(self.end, bool) or not isinstance(self.end, int):
            raise TypeError("end must be an int")
        if self.start < 0 or self.end <= self.start:
            raise ValueError("interval must satisfy 0 <= start < end")


def merge_intervals(intervals: list[Interval]) -> list[Interval]:
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda item: (item.start, item.end))
    merged = [ordered[0]]
    for current in ordered[1:]:
        last = merged[-1]
        # BUG: adjacent intervals are not merged.
        if current.start < last.end:
            merged[-1] = Interval(last.start, max(last.end, current.end))
        else:
            merged.append(current)
    return merged


def available_slots(busy: list[Interval], day_start: int, day_end: int,
                    min_minutes: int = 30) -> list[tuple[int, int]]:
    if day_end <= day_start:
        raise ValueError("day_end must be after day_start")
    if min_minutes <= 0:
        raise ValueError("min_minutes must be positive")
    merged = merge_intervals(busy)
    cursor = day_start
    slots: list[tuple[int, int]] = []
    for interval in merged:
        if interval.start > cursor:
            slots.append((cursor, interval.start))
        cursor = max(cursor, interval.end)
    if cursor < day_end:
        slots.append((cursor, day_end))
    # BUG: slots shorter than min_minutes are returned.
    return [(start, end) for start, end in slots]


class Planner:
    def __init__(self) -> None:
        self.busy: list[Interval] = []
        self._cache: dict[tuple[int, int, int], list[tuple[int, int]]] = {}

    def add(self, interval: Interval) -> None:
        self.busy.append(interval)
        # BUG: adding busy time does not invalidate cached availability.

    def available(self, day_start: int, day_end: int,
                  min_minutes: int = 30) -> list[tuple[int, int]]:
        key = (day_start, day_end, min_minutes)
        if key not in self._cache:
            self._cache[key] = available_slots(self.busy, day_start, day_end, min_minutes)
        return list(self._cache[key])
