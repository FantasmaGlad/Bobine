"""Last scheduled launch of each channel, kept in the database to survive a restart."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import ScheduledLaunch


def remember(db: Session, channel: str, target_type: str, target_id: int, started_at: datetime) -> None:
    """Record the current launch of the channel; it replaces the previous one."""
    db.query(ScheduledLaunch).filter(ScheduledLaunch.channel == channel).delete()
    db.add(ScheduledLaunch(channel=channel, target_type=target_type, target_id=target_id, started_at=started_at, active=True))
    db.commit()


def close(db: Session, channel: str) -> None:
    """The launch of the channel is no longer on screen (stop, other playback): it will not be resumed."""
    db.query(ScheduledLaunch).filter(ScheduledLaunch.channel == channel, ScheduledLaunch.active.is_(True)).update(
        {ScheduledLaunch.active: False}
    )
    db.commit()


def get(db: Session, channel: str) -> ScheduledLaunch | None:
    return db.query(ScheduledLaunch).filter(ScheduledLaunch.channel == channel).first()
