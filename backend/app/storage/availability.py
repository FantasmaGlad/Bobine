"""In-memory registry of the external drives online."""

from __future__ import annotations

import threading

PLACEHOLDER_PREFIX = "external:"

_lock = threading.Lock()
_online: dict[int, str] = {}


def set_online(mapping: dict[int, str]) -> None:
    """Replace the whole set of online drives at once (atomic for the readers)."""
    global _online
    with _lock:
        _online = dict(mapping)


def snapshot() -> dict[int, str]:
    with _lock:
        return dict(_online)


def is_online(storage_id: int | None) -> bool:
    return storage_id is not None and storage_id in _online


def media_available(storage_id: int | None) -> bool:
    """A local media file is always "available" (its absence stays a 404); an external one only while its drive is online."""
    return storage_id is None or storage_id in _online


def placeholder_path(fs_uuid: str, rel_path: str) -> str:
    """Placeholder path of a media file whose drive is absent: unique, never resolvable on disk."""
    return f"{PLACEHOLDER_PREFIX}//{fs_uuid}/{rel_path}"


