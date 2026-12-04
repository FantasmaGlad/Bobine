"""Logo personnalisé : normalisation en PNG, activation et retrait."""

from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings as runtime_settings
from app.database.settings_store import get_setting, put_setting
from app.utils.image_decode.pillow import open_image

from .model import _logo_path


def _write_logo(raw: bytes) -> None:
    import io

    from PIL import Image, UnidentifiedImageError

    try:
        with open_image(io.BytesIO(raw)) as img:
            img = img.convert("RGBA")
            img.thumbnail((800, 800), Image.Resampling.LANCZOS)
            Path(runtime_settings.branding_dir).mkdir(parents=True, exist_ok=True)
            img.save(_logo_path(), "PNG")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError(str(exc)) from exc


def _activate_custom_logo(db: Session) -> None:
    put_setting(db, "active_logo", "custom")
    db.commit()


def _remove_custom_logo(db: Session) -> None:
    _logo_path().unlink(missing_ok=True)
    if get_setting(db, "active_logo") is not None:
        put_setting(db, "active_logo", "default")
        db.commit()
