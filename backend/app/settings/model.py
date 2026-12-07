"""Réglages modifiables : champs, valeurs par défaut, choix admis, modèle de requête, langue enregistrée."""

from pathlib import Path

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import release_channel
from app.config import settings as runtime_settings
from app.database.settings_store import get_setting
from app.media.sidecar import media_native
from app.utils._pydantic_compat import RowId

from . import themes, ui_language

_WRITABLE_NUMERIC_FIELDS = {
    "wait_time_between_courses", "volume_default", "audio_chain_timer_seconds",
    "radio_announcement_fade_ms", "logs_retention_days", "default_coach_background_id",
}
_WRITABLE_STRING_FIELDS = {
    "theme", "theme_mode", "language", "active_logo", "update_channel", "wired_display_mode",
    "display_mode_setting", "auto_update_enabled", "auto_update_time",
    "auto_web_rendition", "media_native", "simplified_ui",
}
_DEFAULTS = {
    "simplified_ui": "false",
    "theme": themes.DEFAULT_THEME,
    "theme_mode": themes.DEFAULT_MODE,
    "language": "fr",
    "active_logo": "default",
    "update_channel": release_channel.DEFAULT_CHANNEL,
    "wired_display_mode": "headless",
    "logs_retention_days": "7",
    "auto_update_enabled": "false",
    "auto_update_time": "03:00",
    "auto_web_rendition": "false",
    "media_native": media_native.DEFAULT_VALUE,
}
BOOLEAN_SETTINGS = ("auto_update_enabled", "auto_web_rendition", "media_native", "simplified_ui")
_LOGO_FILENAME = "logo.png"
_VALID_THEMES = set(themes.THEMES)
_VALID_THEME_MODES = set(themes.MODES)
_VALID_ACTIVE_LOGOS = {"default", "custom"}




class SettingsUpdate(BaseModel):
    wait_time_between_courses: int | None = None
    volume_default: int | None = None
    audio_chain_timer_seconds: int | None = None
    radio_announcement_fade_ms: int | None = None
    logs_retention_days: int | None = None
    default_coach_background_id: RowId | None = None
    theme: str | None = None
    theme_mode: str | None = None
    language: str | None = None
    active_logo: str | None = None
    update_channel: str | None = None
    wired_display_mode: str | None = None
    display_mode_setting: str | None = None
    auto_update_enabled: str | None = None
    auto_update_time: str | None = None
    auto_web_rendition: str | None = None
    media_native: str | None = None
    simplified_ui: str | None = None


def stored_language(db: Session) -> str:
    """Langue enregistrée (valeur par défaut `fr`) ; l'export servi est celui de cette langue au démarrage."""
    value = get_setting(db, "language")
    return value if value in ui_language.LANGUAGES else ui_language.DEFAULT_LANGUAGE


def _logo_path() -> Path:
    return Path(runtime_settings.branding_dir) / _LOGO_FILENAME
