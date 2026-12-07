"""Logo personnalisé : normalisation en PNG, activation et retrait."""

from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings as runtime_settings
from app.database.settings_store import get_setting, put_setting
from app.media import images

from .model import _logo_path


def _write_logo(raw: bytes) -> None:
    png = images.fit_png(raw, (800, 800))
    try:
        Path(runtime_settings.branding_dir).mkdir(parents=True, exist_ok=True)
        _logo_path().write_bytes(png)
    except OSError as exc:
        raise ValueError(str(exc)) from exc


def _activate_custom_logo(db: Session) -> None:
    put_setting(db, "active_logo", "custom")
    db.commit()


def _remove_custom_logo(db: Session) -> None:
    _logo_path().unlink(missing_ok=True)
    if get_setting(db, "active_logo") is not None:
        put_setting(db, "active_logo", "default")
        db.commit()
