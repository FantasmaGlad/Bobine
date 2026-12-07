import os
from pathlib import Path

from .common import ensure_dir


def data_root() -> Path | None:
    android_data_dir = os.environ.get("BOBINE_ANDROID_DATA_DIR")
    return ensure_dir(Path(android_data_dir)) if android_data_dir else None


def internal_root() -> Path | None:
    android_internal_dir = os.environ.get("BOBINE_ANDROID_INTERNAL_DIR")
    if not android_internal_dir:
        return None
    target = Path(android_internal_dir)
    try:
        target.mkdir(parents=True, exist_ok=True)
    except Exception:
        return None
    return target


def global_config_path() -> Path | None:
    return None
