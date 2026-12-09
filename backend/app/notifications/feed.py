"""Préférences de notification et fil des évènements à montrer, lu dans le journal d'activité."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.settings_store import get_setting, put_setting
from app.models import ActivityLog
from app.settings import ui_language

from .catalog import CATALOG, Notice

FEED_PAGE = 20
LATEST_SINCE = datetime(9999, 12, 31, tzinfo=timezone.utc).timestamp()
_FLAGS = {"true": True, "false": False}


def is_enabled(db: Session, notice: Notice) -> bool:
    return _FLAGS.get(get_setting(db, notice.setting), notice.enabled)


def set_enabled(db: Session, notice: Notice, enabled: bool) -> None:
    put_setting(db, notice.setting, "true" if enabled else "false")
    db.commit()


def title_of(notice: Notice) -> str:
    return notice.title if ui_language.served() == ui_language.DEFAULT_LANGUAGE else notice.title_en


def state_of(db: Session, notice: Notice) -> dict[str, Any]:
    return {"id": notice.id, "title": title_of(notice), "enabled": is_enabled(db, notice), "default": notice.enabled}


def states(db: Session) -> list[dict[str, Any]]:
    return [state_of(db, notice) for notice in CATALOG]


def pending(db: Session, after: int = 0, since: float | None = None) -> dict[str, Any]:
    """Évènements activés du journal après l'identifiant `after` et l'instant `since` (secondes Unix), les plus anciens d'abord."""
    notice_of = {event: notice for notice in CATALOG if is_enabled(db, notice) for event in notice.events}
    query = db.query(ActivityLog).filter(ActivityLog.id > after, ActivityLog.event_type.in_(notice_of))
    if since is not None:
        query = query.filter(ActivityLog.timestamp >= datetime.fromtimestamp(since, timezone.utc).replace(tzinfo=None))
    rows = query.order_by(ActivityLog.id).limit(FEED_PAGE).all()
    return {
        "items": [
            {"id": row.id, "timestamp": row.timestamp, "event": notice_of[row.event_type].id,
             "title": title_of(notice_of[row.event_type]), "detail": row.detail}
            for row in rows
        ],
        "last_id": db.query(func.max(ActivityLog.id)).scalar() or 0,
    }
