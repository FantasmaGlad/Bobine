"""Réglages modifiables : table (type, valeur par défaut, choix admis, portable, diffusé), modèle de requête, langue enregistrée."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import release_channel
from app.config import settings as runtime_settings
from app.database.settings_store import get_setting
from app.api.schema import RowId
from app.outputs.display_state import VALID_DISPLAY_MODE_SETTINGS

from . import themes, ui_language

_FLAG_VALUES = ("true", "false")
_LOGO_FILENAME = "logo.png"


@dataclass(frozen=True)
class Setting:
    key: str
    kind: Literal["number", "text", "flag"]
    default: str | None = None
    choices: tuple[str, ...] | None = None
    refusal: str = ""
    portable: bool = False
    broadcast: bool = False


def _flag(key: str, refusal: str = "", **facts) -> Setting:
    return Setting(key, "flag", choices=_FLAG_VALUES, refusal=refusal or f"{key} invalide (attendu 'true' ou 'false')", **facts)


def _one_of(values: tuple[str, ...]) -> str:
    return f"attendu l'un de : {', '.join(values)}"


def _either(values: tuple[str, ...]) -> str:
    return "attendu " + " ou ".join(f"'{value}'" for value in values)


_ACTIVE_LOGOS = ("default", "custom")
_DISPLAY_MODE_REFUSAL = f"Mode d'affichage invalide ({_one_of(VALID_DISPLAY_MODE_SETTINGS)})"

SETTINGS: dict[str, Setting] = {setting.key: setting for setting in (
    Setting("theme", "text", default=themes.DEFAULT_THEME, choices=themes.THEMES, portable=True, broadcast=True,
            refusal=f"Thème invalide ({_one_of(tuple(sorted(themes.THEMES)))})"),
    Setting("theme_mode", "text", default=themes.DEFAULT_MODE, choices=themes.MODES, portable=True, broadcast=True,
            refusal=f"Mode de thème invalide ({_one_of(themes.MODES)})"),
    Setting("language", "text", default=ui_language.DEFAULT_LANGUAGE, choices=ui_language.LANGUAGES, portable=True, broadcast=True,
            refusal=f"Langue invalide ({_either(ui_language.LANGUAGES)})"),
    Setting("active_logo", "text", default=_ACTIVE_LOGOS[0], choices=_ACTIVE_LOGOS, portable=True, broadcast=True,
            refusal=f"Logo actif invalide ({_either(_ACTIVE_LOGOS)})"),
    Setting("update_channel", "text", choices=release_channel.CHANNEL_IDS, portable=True, broadcast=True,
            refusal=f"Canal de mise à jour invalide ({_one_of(tuple(repr(channel) for channel in release_channel.CHANNEL_IDS))})"),
    _flag("auto_update_enabled", default="false", portable=True),
    Setting("auto_update_time", "text", default="03:00", portable=True),
    Setting("wait_time_between_courses", "number", portable=True, broadcast=True),
    Setting("volume_default", "number", portable=True),
    Setting("audio_chain_timer_seconds", "number", portable=True),
    Setting("logs_retention_days", "number", default="7", portable=True),
    Setting("radio_announcement_fade_ms", "number", portable=True),
    _flag("auto_web_rendition", default="false", portable=True),
    _flag("simplified_ui", "Interface simplifiée invalide (attendu 'true' ou 'false')", portable=True, broadcast=True),
    Setting("default_coach_background_id", "number"),
    Setting("wired_display_mode", "text", choices=VALID_DISPLAY_MODE_SETTINGS, refusal=_DISPLAY_MODE_REFUSAL, broadcast=True),
    Setting("display_mode_setting", "text", choices=VALID_DISPLAY_MODE_SETTINGS, refusal=_DISPLAY_MODE_REFUSAL, broadcast=True),
    _flag("media_native"),
)}
PORTABLE_SETTINGS = tuple(key for key, setting in SETTINGS.items() if setting.portable)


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
