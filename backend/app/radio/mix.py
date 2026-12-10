"""Application mixing desk of a radio output."""
import json
import logging
import math
from typing import Any

from sqlalchemy.orm import Session

from app.radio.sound import default_sound, sanitize_sound
from app.database.settings_store import get_setting, put_setting

logger = logging.getLogger(__name__)

GAIN_MIN_DB = -40
GAIN_MAX_DB = 6
STRIPS = ("music", "announcements")


def default_mix() -> dict[str, Any]:
    """Neutral settings (never the shared object)."""
    return {
        "master": {"gain_db": 0, "muted": False},
        "music": {"gain_db": 0, "muted": False, "solo": False},
        "announcements": {"gain_db": 0, "muted": False, "solo": False, "sound": default_sound()},
    }


def _gain(value: Any, fallback: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return fallback
    if isinstance(value, float):
        if not math.isfinite(value):
            return fallback
        value = math.floor(value + 0.5)
    return max(GAIN_MIN_DB, min(GAIN_MAX_DB, value))


def _flag(value: Any, fallback: bool) -> bool:
    return value if isinstance(value, bool) else fallback


def sanitize_mix(raw: Any, base: dict[str, Any] | None = None) -> dict[str, Any]:
    """Valid settings from any input; absent or invalid fields take the value of `base` (current settings), otherwise the neutral value."""
    neutral = default_mix()
    current = base if isinstance(base, dict) else neutral
    data = raw if isinstance(raw, dict) else {}

    def section(name: str) -> tuple[dict[str, Any], dict[str, Any]]:
        incoming = data.get(name)
        previous = current.get(name)
        return (incoming if isinstance(incoming, dict) else {}), (previous if isinstance(previous, dict) else neutral[name])

    master_in, master_prev = section("master")
    result: dict[str, Any] = {
        "master": {
            "gain_db": _gain(master_in.get("gain_db"), _gain(master_prev.get("gain_db"), 0)),
            "muted": _flag(master_in.get("muted"), _flag(master_prev.get("muted"), False)),
        }
    }
    for strip in STRIPS:
        incoming, previous = section(strip)
        entry: dict[str, Any] = {
            "gain_db": _gain(incoming.get("gain_db"), _gain(previous.get("gain_db"), 0)),
            "muted": _flag(incoming.get("muted"), _flag(previous.get("muted"), False)),
            "solo": _flag(incoming.get("solo"), _flag(previous.get("solo"), False)),
        }
        if strip == "announcements":
            entry["sound"] = sanitize_sound(incoming.get("sound"), base=previous.get("sound") if isinstance(previous.get("sound"), dict) else None)
        result[strip] = entry
    return result


def mix_setting_key(radio_channel: str) -> str:
    from app.radio.channels import normalize_radio_channel

    return f"radio_mix_{normalize_radio_channel(radio_channel)}"


def load_mix(db: Session, radio_channel: str) -> dict[str, Any]:
    """Persisted settings of an output, or neutral settings (never an exception: a corrupted JSON does not block startup)."""
    value = get_setting(db, mix_setting_key(radio_channel))
    if not value:
        return default_mix()
    try:
        return sanitize_mix(json.loads(value))
    except (TypeError, ValueError):
        logger.warning("Réglage de mixage illisible pour %s, réglages neutres utilisés", radio_channel)
        return default_mix()


def save_mix(db: Session, radio_channel: str, mix: dict[str, Any]) -> None:
    key = mix_setting_key(radio_channel)
    payload = json.dumps(sanitize_mix(mix))
    put_setting(db, key, payload)
    db.commit()


def load_all_mixes_into_managers(db: Session) -> None:
    """Load the persisted mixes into the state of every radio engine (at startup)."""
    from app.api.contract import RADIO_CHANNELS
    from app.radio.manager import get_all_radio_managers

    managers = get_all_radio_managers()
    for radio_channel in RADIO_CHANNELS:
        manager = managers.get(radio_channel)
        if manager is not None:
            manager.state["mix"] = load_mix(db, radio_channel)


def sanitize_levels(raw: Any) -> dict[str, int]:
    """Meter levels reported by the player: `{strip: 0..100}` for the known strips only."""
    if not isinstance(raw, dict):
        return {}
    levels: dict[str, int] = {}
    for name in ("music", "announcements", "master"):
        value = raw.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
            continue
        levels[name] = max(0, min(100, int(round(value))))
    return levels
