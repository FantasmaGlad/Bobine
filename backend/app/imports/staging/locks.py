"""One write at a time per upload session."""

import threading

from fastapi import HTTPException

_locks_guard = threading.Lock()
_active: set[str] = set()


def acquire(upload_id: str) -> None:
    """One `PATCH` at a time per session: two concurrent writes at different positions would corrupt the file (409 for the second)."""
    with _locks_guard:
        if upload_id in _active:
            raise HTTPException(status_code=409, detail="Un transfert est déjà en cours pour ce fichier")
        _active.add(upload_id)


def release(upload_id: str) -> None:
    with _locks_guard:
        _active.discard(upload_id)
