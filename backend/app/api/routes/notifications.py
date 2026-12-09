"""Notifications : fil des évènements à montrer et préférence par évènement."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.contract import ROW_ID_MAX
from app.database import get_db
from app.notifications import feed
from app.notifications.catalog import get_notice

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


class Notification(BaseModel):
    id: int
    timestamp: datetime
    event: str
    title: str
    detail: str | None


class NotificationFeed(BaseModel):
    items: list[Notification]
    last_id: int


class NoticeState(BaseModel):
    id: str
    title: str
    enabled: bool
    default: bool


class NoticeToggle(BaseModel):
    enabled: bool


@router.get("", response_model=NotificationFeed)
def get_notifications(
    after: int = Query(0, ge=0, le=ROW_ID_MAX),
    since: float | None = Query(None, ge=0, le=feed.LATEST_SINCE),
    db: Session = Depends(get_db),
):
    """Évènements activés du journal d'activité après l'identifiant `after` et l'instant `since` (secondes Unix), vingt au plus, les plus anciens d'abord."""
    return feed.pending(db, after, since)


@router.get("/events", response_model=list[NoticeState])
def list_notification_events(db: Session = Depends(get_db)):
    """Évènements qui peuvent être notifiés, avec leur état et leur état par défaut."""
    return feed.states(db)


@router.put("/events/{event}", response_model=NoticeState)
def set_notification_event(event: str, payload: NoticeToggle, db: Session = Depends(get_db)):
    """Active ou désactive la notification d'un évènement."""
    notice = get_notice(event)
    if notice is None:
        raise HTTPException(status_code=404, detail="Évènement de notification inconnu")
    feed.set_enabled(db, notice, payload.enabled)
    return feed.state_of(db, notice)
