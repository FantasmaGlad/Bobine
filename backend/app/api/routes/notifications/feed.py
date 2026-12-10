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
    """Enabled events of the activity log after the identifier `after` and the instant `since` (Unix seconds), twenty at most, oldest first."""
    return feed.pending(db, after, since)


@router.get("/events", response_model=list[NoticeState])
def list_notification_events(db: Session = Depends(get_db)):
    """Events that can be notified, with their state and their default state."""
    return feed.states(db)


@router.put("/events/{event}", response_model=NoticeState)
def set_notification_event(event: str, payload: NoticeToggle, db: Session = Depends(get_db)):
    """Enable or disable the notification of an event."""
    notice = get_notice(event)
    if notice is None:
        raise HTTPException(status_code=404, detail="Évènement de notification inconnu")
    feed.set_enabled(db, notice, payload.enabled)
    return feed.state_of(db, notice)
