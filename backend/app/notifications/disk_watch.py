"""Stockage local passé sous la réserve qu'exige une copie : journalisé une fois, jusqu'au retour au-dessus."""
from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from app.events.activity_log import log_activity
from app.storage import verified_copy

_low = False


def check(db: Session, free_bytes: Callable[[], int] = verified_copy.free_bytes) -> None:
    global _low
    free = free_bytes()
    low = free < verified_copy.RESERVE_BYTES
    if low and not _low:
        log_activity(db, "disk_space_low", f"{free // 1024**2} MiB")
    _low = low
