"""Sound settings of a radio output (5-band equalizer, bass, loudness, limiter)."""
import json
import logging
import math
from typing import Any

from sqlalchemy.orm import Session

from app.database.settings_store import get_setting, put_setting

logger = logging.getLogger(__name__)

BAND_COUNT = 5
BAND_GAIN_MIN_DB = -12
BAND_GAIN_MAX_DB = 12
BASS_BOOST_MAX_DB = 12
PRESET_MAX_LENGTH = 40

DEFAULT_SOUND: dict[str, Any] = {
    "enabled": True,
    "bands": [0] * BAND_COUNT,
    "bass_boost": 0,
    "loudness": False,
    "limiter": True,
    "preset": None,
}


def default_sound() -> dict[str, Any]:
    """Independent copy of the neutral settings (never the shared object)."""
    return {**DEFAULT_SOUND, "bands": list(DEFAULT_SOUND["bands"])}


def _clamp_int(value: Any, low: int, high: int, fallback: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return fallback
    if isinstance(value, float):
        if not math.isfinite(value):
            return fallback
        value = math.floor(value + 0.5)
    return max(low, min(high, value))


def _as_bool(value: Any, fallback: bool) -> bool:
    return value if isinstance(value, bool) else fallback


def sanitize_sound(raw: Any, base: dict[str, Any] | None = None) -> dict[str, Any]:
    """Valid settings from any input."""
    current = base if isinstance(base, dict) else DEFAULT_SOUND
    if not isinstance(raw, dict):
        raw = {}

    bands_in = raw.get("bands")
    current_bands = current.get("bands") or DEFAULT_SOUND["bands"]
    bands: list[int] = []
    for i in range(BAND_COUNT):
        previous = current_bands[i] if i < len(current_bands) else 0
        previous = _clamp_int(previous, BAND_GAIN_MIN_DB, BAND_GAIN_MAX_DB, 0)
        if isinstance(bands_in, list) and i < len(bands_in):
            bands.append(_clamp_int(bands_in[i], BAND_GAIN_MIN_DB, BAND_GAIN_MAX_DB, previous))
        else:
            bands.append(previous)

    preset = raw["preset"] if "preset" in raw else current.get("preset")
    if preset is not None:
        preset = preset.strip()[:PRESET_MAX_LENGTH] if isinstance(preset, str) else None
        preset = preset or None

    return {
        "enabled": _as_bool(raw.get("enabled"), _as_bool(current.get("enabled"), True)),
        "bands": bands,
        "bass_boost": _clamp_int(
            raw.get("bass_boost"), 0, BASS_BOOST_MAX_DB,
            _clamp_int(current.get("bass_boost"), 0, BASS_BOOST_MAX_DB, 0),
        ),
        "loudness": _as_bool(raw.get("loudness"), _as_bool(current.get("loudness"), False)),
        "limiter": _as_bool(raw.get("limiter"), _as_bool(current.get("limiter"), True)),
        "preset": preset,
    }


def sound_setting_key(radio_channel: str) -> str:
    from app.radio.channels import normalize_radio_channel

    return f"radio_sound_{normalize_radio_channel(radio_channel)}"


def load_sound(db: Session, radio_channel: str) -> dict[str, Any]:
    """Persisted settings of an output, or neutral settings when absent or unreadable (never an exception: a corrupted JSON must not prevent startup)."""
    value = get_setting(db, sound_setting_key(radio_channel))
    if not value:
        return default_sound()
    try:
        return sanitize_sound(json.loads(value))
    except (TypeError, ValueError):
        logger.warning(f"Réglage de son illisible pour {radio_channel}, réglages neutres utilisés")
        return default_sound()


def save_sound(db: Session, radio_channel: str, sound: dict[str, Any]) -> None:
    key = sound_setting_key(radio_channel)
    payload = json.dumps(sanitize_sound(sound))
    put_setting(db, key, payload)
    db.commit()


def load_all_sounds_into_managers(db: Session) -> None:
    """Load the persisted settings into the state of every radio engine (at startup)."""
    from app.api.contract import RADIO_CHANNELS
    from app.radio.manager import get_all_radio_managers

    managers = get_all_radio_managers()
    for radio_channel in RADIO_CHANNELS:
        manager = managers.get(radio_channel)
        if manager is not None:
            manager.state["sound"] = load_sound(db, radio_channel)
