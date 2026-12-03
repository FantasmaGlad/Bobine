"""Socle des réglages : routeur commun et chemin de la base SQLite."""

from pathlib import Path

from fastapi import APIRouter

from app.config import settings as runtime_settings


def _get_sqlite_db_path() -> Path | None:
    db_url = runtime_settings.database_url
    if db_url.startswith("sqlite:///"):
        path_str = db_url[len("sqlite:///"):]
        return Path(path_str).resolve()
    return None


router = APIRouter(prefix="/api/settings", tags=["settings"])
