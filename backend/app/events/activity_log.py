import asyncio
import logging

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import ActivityLog

logger = logging.getLogger(__name__)


def log_activity(db: Session, event_type: str, detail: str | None = None) -> None:
    """Record an event in the activity log read from the interface: uploads, imports, playback, playlists, schedules, overrides."""
    try:
        db.add(ActivityLog(event_type=event_type, detail=detail))
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Échec de l'écriture du log d'activité ({event_type}): {e}")


def _record(event_type: str, detail: str | None) -> None:
    with SessionLocal() as db:
        log_activity(db, event_type, detail)


def record_activity(event_type: str, detail: str | None = None) -> None:
    """`log_activity` with its own session, never on the loop: for a thread or a task that has none."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        _record(event_type, detail)
        return
    loop.run_in_executor(None, _record, event_type, detail)
