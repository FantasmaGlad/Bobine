import logging
import os
import sys
import tomllib
from pathlib import Path
try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
except ImportError:
    from pydantic import BaseSettings

    SettingsConfigDict = None

from app.api.contract import CONFIG_FILE_MAX_BYTES, DEFAULT_PORT
from app.paths import ROOT_DIR, data_root, global_config_path
from app.utils.android_runtime import is_android

logger = logging.getLogger(__name__)

def _data_root() -> Path:
    return data_root(ROOT_DIR)


DATA_ROOT = _data_root()


def _android_internal_root() -> Path | None:
    if not is_android():
        return None
    android_internal_dir = os.environ.get("BOBINE_ANDROID_INTERNAL_DIR")
    if not android_internal_dir:
        return None
    target = Path(android_internal_dir)
    try:
        target.mkdir(parents=True, exist_ok=True)
    except Exception:
        return None
    return target


_ANDROID_INTERNAL_ROOT_FIELDS = {"thumbnails_dir", "branding_dir", "logs_dir", "radio_covers_dir"}


def _global_config_path() -> Path:
    return global_config_path()


class Settings(BaseSettings):
    database_url: str = "sqlite:///data/database.db"

    media_dir: str = "data/videos"
    watch_dir: str = "data/watched"
    thumbnails_dir: str = "data/thumbnails"

    backgrounds_dir: str = "data/backgrounds"
    backgrounds_watch_dir: str = "data/backgrounds_watched"

    visuals_dir: str = "data/visuals"
    visuals_watch_dir: str = "data/visuals_watched"

    audio_dir: str = "data/audio"
    audio_watch_dir: str = "data/audio_watched"

    radio_dir: str = "data/radio"
    radio_covers_dir: str = "data/radio_covers"
    radio_announcements_dir: str = "data/radio_announcements"
    radio_watch_dir: str = "data/radio_watched"

    branding_dir: str = "data/branding"

    logs_dir: str = "data/logs"

    subtitles_dir: str = "data/subtitles"

    audio_chain_timer_seconds: int = 5

    host: str = "0.0.0.0"
    port: int = DEFAULT_PORT

    wait_time_between_courses: int = 0
    volume_default: int = 100
    logs_retention_days: int = 7

    radio_volume_default: int = 100
    radio_crossfade_seconds: int = 4
    radio_announcement_duck_level: int = 15
    radio_announcement_fade_ms: int = 1500
    radio_autostart_on_boot: bool = True

    if SettingsConfigDict is not None:
        model_config = SettingsConfigDict(env_prefix="BOBINE_")
    else:

        class Config:
            env_prefix = "BOBINE_"

    @property
    def technical_log_path(self) -> Path:
        return Path(self.logs_dir) / "technical.log"


SHOWN_DATA_DIRS = (
    "media_dir", "watch_dir", "thumbnails_dir", "backgrounds_dir", "backgrounds_watch_dir", "audio_dir",
    "audio_watch_dir", "radio_dir", "radio_watch_dir", "radio_covers_dir", "radio_announcements_dir", "branding_dir",
    "logs_dir", "subtitles_dir",
)
DATA_DIRS = (*SHOWN_DATA_DIRS, "visuals_dir", "visuals_watch_dir")

def _read_config_file() -> dict:
    local_config = ROOT_DIR / "config.toml"
    global_config = _global_config_path()
    config_path = global_config if global_config.exists() else local_config if local_config.exists() else None
    if not config_path:
        return {}
    try:
        with open(config_path, "rb") as f:
            content = f.read(CONFIG_FILE_MAX_BYTES + 1)
        if len(content) > CONFIG_FILE_MAX_BYTES:
            raise ValueError(f"{config_path.name} dépasse {CONFIG_FILE_MAX_BYTES} octets")
        return tomllib.loads(content.decode("utf-8"))
    except Exception as e:
        print(f"Erreur lors du chargement de la configuration TOML: {e}", file=sys.stderr)
        return {}


def _flatten(config_data: dict) -> dict:
    flat_config = {}
    for section_key, section_val in config_data.items():
        if isinstance(section_val, dict):
            flat_config.update(section_val)
        else:
            flat_config[section_key] = section_val
    return {name: value for name, value in flat_config.items() if f"BOBINE_{name.upper()}" not in os.environ}


def _anchor_paths(settings: Settings) -> None:
    for path_attr in DATA_DIRS:
        path = Path(getattr(settings, path_attr))
        if path.is_absolute():
            continue
        root = DATA_ROOT
        if path_attr in _ANDROID_INTERNAL_ROOT_FIELDS:
            root = _android_internal_root() or DATA_ROOT
        setattr(settings, path_attr, str((root / path).resolve()))
    if settings.database_url.startswith("sqlite:///"):
        db_path = Path(settings.database_url[len("sqlite:///"):])
        if not db_path.is_absolute():
            db_root = _android_internal_root() or DATA_ROOT
            settings.database_url = f"sqlite:///{(db_root / db_path).resolve()}"


def load_settings() -> Settings:
    settings = Settings(**_flatten(_read_config_file()))
    _anchor_paths(settings)
    _apply_db_overrides(settings)
    return settings


_DB_OVERRIDABLE_FIELDS = (
    "wait_time_between_courses",
    "volume_default",
    "audio_chain_timer_seconds",
    "radio_volume_default",
    "radio_crossfade_seconds",
    "radio_announcement_duck_level",
    "radio_announcement_fade_ms",
)


def _apply_db_overrides(settings: "Settings") -> None:
    if not settings.database_url.startswith("sqlite:///"):
        return
    db_path = Path(settings.database_url[len("sqlite:///"):])
    if not db_path.exists():
        return

    import sqlite3

    try:
        conn = sqlite3.connect(str(db_path))
        try:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        finally:
            conn.close()
    except sqlite3.Error:
        return

    overrides = {key: value for key, value in rows if key in _DB_OVERRIDABLE_FIELDS}
    for key, value in overrides.items():
        try:
            setattr(settings, key, int(value))
        except (TypeError, ValueError):
            logger.warning("Stored setting %s ignored: %r is not a whole number", key, value)


settings = load_settings()


