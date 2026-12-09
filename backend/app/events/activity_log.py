import asyncio
import logging

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import ActivityLog

logger = logging.getLogger(__name__)


def log_activity(db: Session, event_type: str, detail: str | None = None) -> None:
    """Enregistre un évènement dans le log d'activité, consultable depuis l'interface : téléversements, imports, lectures, playlists, programmations, overrides."""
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
    """`log_activity` avec sa propre session, jamais sur la boucle : pour un fil ou une tâche qui n'en a pas."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        _record(event_type, detail)
        return
    loop.run_in_executor(None, _record, event_type, detail)
