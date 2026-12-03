"""Programmes déjà présents dans la bibliothèque, par type de média."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AudioCourse, Video


def _distinct(db: Session, column) -> list[str]:
    rows = db.query(column).filter(column.isnot(None), column != "").distinct().all()
    return sorted({row[0] for row in rows}, key=str.casefold)


def video_programs(db: Session) -> list[str]:
    return _distinct(db, Video.program)


def audio_programs(db: Session) -> list[str]:
    return _distinct(db, AudioCourse.program)
