"""Removal of abandoned and stale upload sessions."""

import logging
import time

from app.imports.staging import store

logger = logging.getLogger(__name__)

STALE_AFTER_SECONDS = 24 * 3600


def abort(upload_id: str) -> None:
    store.validate_id(upload_id)
    try:
        received = store.part_path(upload_id).stat().st_size
    except OSError:
        received = 0
    logger.info("Upload %s abandoned by the client (%d bytes received, files deleted)", store.short_id(upload_id), received)
    for path in (store.part_path(upload_id), store.meta_path(upload_id)):
        try:
            path.unlink()
        except OSError:
            pass


def purge_stale() -> int:
    """Delete the sessions abandoned for more than 24 h (called at every creation and at startup): an interrupted transfer must not hold several GB in the temporary folder forever."""
    removed = 0
    now = time.time()
    for path in store.staging_dir().glob("*"):
        try:
            if path.name.endswith((".part", ".json")) and now - path.stat().st_mtime > STALE_AFTER_SECONDS:
                path.unlink()
                removed += 1
        except OSError:
            pass
    if removed:
        logger.info("Stale uploads purged: %d file(s) older than %d h deleted", removed, STALE_AFTER_SECONDS // 3600)
    return removed
