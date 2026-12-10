"""ffmpeg encode speed history: stores, per (encoder, resolution tier) pair, the mean speed really observed."""

import json
import logging

from app.database import SessionLocal
from app.database.settings_store import get_setting, put_setting

logger = logging.getLogger(__name__)

_SETTING_PREFIX = "encode_speed_stats:"
_EMA_ALPHA = 0.3

_DEFAULT_SPEED_BY_ENCODER = {
    "h264_mediacodec": 2.0,
    "h264_videotoolbox": 3.0,
    "h264_vaapi": 2.5,
    "h264_qsv": 2.5,
    "libx264": 1.0,
}


def resolution_bucket(width: int | None, height: int | None) -> str:
    """Same tiers as `get_target_bitrate`: the encode speed depends first on the source resolution, not on its exact pixel count."""
    w = width or 1920
    h = height or 1080
    pixels = w * h
    if pixels >= 3840 * 2160 * 0.8:
        return "4k"
    if pixels >= 2560 * 1440 * 0.8:
        return "2k"
    return "1080p"


def _key(encoder_name: str, bucket: str) -> str:
    return f"{_SETTING_PREFIX}{encoder_name}:{bucket}"


def get_estimated_speed(encoder_name: str, bucket: str) -> float:
    """Mean speed (times real time) observed for this (encoder, resolution) pair, or a default mark while no sample exists."""
    db = SessionLocal()
    try:
        value = get_setting(db, _key(encoder_name, bucket))
        if value is not None:
            try:
                speed = float(json.loads(value).get("avg_speed"))
                if speed > 0:
                    return speed
            except (ValueError, TypeError, AttributeError):
                pass
    finally:
        db.close()
    return _DEFAULT_SPEED_BY_ENCODER.get(encoder_name, 1.0)


def record_speed_sample(encoder_name: str, bucket: str, speed_factor: float) -> None:
    """Update the moving average of the encode speed for this (encoder, resolution) pair, after every successful re-encode."""
    if not speed_factor or speed_factor <= 0:
        return
    key = _key(encoder_name, bucket)
    db = SessionLocal()
    try:
        value = get_setting(db, key)
        average = speed_factor
        if value is not None:
            try:
                prev = float(json.loads(value).get("avg_speed", speed_factor))
            except (ValueError, TypeError, AttributeError):
                prev = speed_factor
            average = prev + _EMA_ALPHA * (speed_factor - prev)
        put_setting(db, key, json.dumps({"avg_speed": round(average, 3)}))
        db.commit()
    except Exception as e:
        logger.warning(f"Impossible d'enregistrer l'échantillon de vitesse d'encodage ({key}): {e}")
        db.rollback()
    finally:
        db.close()
