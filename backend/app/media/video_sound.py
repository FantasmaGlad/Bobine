"""Sound settings of a video channel (wired, network): same settings and same bounds as those of the radio."""
from __future__ import annotations

import json
import logging
from typing import Any

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.api.contract import CHANNELS, DEFAULT_CHANNEL
from app.radio.sound import default_sound, sanitize_sound
from app.database.settings_store import get_setting, put_setting

logger = logging.getLogger(__name__)


def video_sound_setting_key(channel: str) -> str:
    return f"video_sound_{channel if channel in CHANNELS else DEFAULT_CHANNEL}"


def load_video_sound(db: Session, channel: str) -> dict[str, Any]:
    """Persisted settings of a channel, or neutral settings when absent or unreadable (never an exception)."""
    value = get_setting(db, video_sound_setting_key(channel))
    if not value:
        return default_sound()
    try:
        return sanitize_sound(json.loads(value))
    except (TypeError, ValueError):
        logger.warning("Réglage de son illisible pour le canal %s, réglages neutres utilisés", channel)
        return default_sound()


def save_video_sound(db: Session, channel: str, sound: dict[str, Any]) -> None:
    key = video_sound_setting_key(channel)
    payload = json.dumps(sanitize_sound(sound))
    put_setting(db, key, payload)
    db.commit()


def load_all_video_sounds_into_managers(db: Session) -> None:
    """Load the persisted settings into the state of every video channel (at startup)."""
    from app.playback.manager import get_all_playback_managers

    for channel, manager in get_all_playback_managers().items():
        manager.state["sound"] = load_video_sound(db, channel)


async def apply_video_sound(db: Session, manager, raw, client_ts: float | None = None) -> dict[str, Any]:
    """Sound settings of one channel: bounded (never an error), absent fields unchanged; persisted then broadcast."""
    from app import config_mirror

    sound = sanitize_sound(raw, base=manager.state.get("sound"))
    await run_in_threadpool(save_video_sound, db, manager.channel, sound)
    await manager.set_sound(sound, client_ts)
    config_mirror.schedule_mirror()
    return sound
