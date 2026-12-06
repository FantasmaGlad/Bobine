"""File de lecture d'une radio : piste suivante, durée restante et page, sans effet sur l'état."""

from __future__ import annotations

from typing import Callable

DEFAULT_PAGE = 100


def next_position(order: list[dict], after: int, wrap: bool, available: Callable[[object], bool]) -> int | None:
    count = len(order)
    candidates = range(after + 1, count + after + 1 if wrap else count)
    return next((i % count for i in candidates if available(order[i % count].get("storage_id"))), None)


def upcoming_seconds(order: list[dict], index: int | None) -> float:
    first = 0 if index is None else index + 1
    return float(sum(track.get("duration_seconds") or 0 for track in order[first:]))


def queue_page(order: list[dict], offset: int, limit: int | None) -> list[dict]:
    return order[offset:offset + (limit or DEFAULT_PAGE)]
