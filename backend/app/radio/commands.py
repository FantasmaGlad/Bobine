"""Radio commands shared by the REST routes and the playback command channel."""
from __future__ import annotations

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import RadioAnnouncement
from app.events.activity_log import log_activity
from app.radio.sound import sanitize_sound, save_sound


async def apply_sound(db: Session, manager, raw, client_ts: float | None = None) -> dict:
    """Sound settings of one output: bounded values (never an error), absent fields unchanged; persisted, broadcast with the engine state; returns a copy of the requested configuration."""
    from app import config_mirror

    sound = sanitize_sound(raw, base=manager.state.get("sound"))
    await run_in_threadpool(save_sound, db, manager.channel, sound)
    await manager.set_sound(sound, client_ts)
    config_mirror.schedule_mirror()
    return sound


def resolve_announcement(db: Session, announcement_id) -> RadioAnnouncement | None:
    """Targeted active announcement, or a random draw among the active ones when `announcement_id` is absent."""
    query = db.query(RadioAnnouncement).filter(RadioAnnouncement.enabled == True)
    if announcement_id:
        return query.filter(RadioAnnouncement.id == announcement_id).first()
    return query.order_by(func.random()).first()


async def play_announcement_now(db: Session, managers, announcement: RadioAnnouncement, client_ts: float | None = None) -> dict:
    """Manual trigger, always in "duck" mode (immediate fade, the music goes on), on every given output."""
    payload = {"id": announcement.id, "description": announcement.description}
    for manager in managers:
        await manager.play_announcement(payload, mode="duck", client_ts=client_ts)
    await run_in_threadpool(log_activity, db, "radio_announcement_played", announcement.description)
    return payload
