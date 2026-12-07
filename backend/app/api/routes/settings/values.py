"""Routes des réglages : lecture, écriture, logo personnalisé, état du composant audio natif."""

import io
import logging
from typing import Any

from fastapi import (
    Depends,
    File,
    HTTPException,
    UploadFile,
)
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.bounded_copy import copy_bounded
from app.api.contract import IMAGE_UPLOAD_MAX_BYTES
from app.database import get_db
from app.settings.logo import _activate_custom_logo, _remove_custom_logo, _write_logo
from app.settings.model import SettingsUpdate
from app.settings.values import _store_settings, publish_settings_change, read_settings, settings_updates
from app.media.sidecar import media_native
from app.events.ws_manager import manager as ws_manager

from .core import router

logger = logging.getLogger(__name__)


@router.get("")
def get_settings(db: Session = Depends(get_db)) -> dict[str, Any]:
    return read_settings(db)


@router.get("/media-native")
async def get_media_native_status() -> dict[str, Any]:
    """État réel du composant audio natif : désactivé, actif, en repli ou absent."""
    return await run_in_threadpool(media_native.status)


@router.put("")
async def update_settings(payload: SettingsUpdate, db: Session = Depends(get_db)) -> dict[str, Any]:
    updates = settings_updates(payload)
    if not updates:
        raise HTTPException(status_code=422, detail="Aucun paramètre fourni")
    result = await run_in_threadpool(_store_settings, updates, db)
    logger.info("Paramètres mis à jour : %s", ", ".join(sorted(updates)))
    return await publish_settings_change(updates, result)


def _logo_bytes(file: UploadFile) -> bytes:
    buffer = io.BytesIO()
    copy_bounded(file.file, buffer, IMAGE_UPLOAD_MAX_BYTES)
    return buffer.getvalue()


@router.post("/logo")
async def upload_logo(file: UploadFile = File(...), db: Session = Depends(get_db)) -> dict[str, Any]:
    """Upload d'un logo personnalisé : normalisé en PNG sous un nom fixe (`_LOGO_FILENAME`) pour une URL stable (/api/branding/logo.png), remplace tout logo custom précédent."""
    raw = await run_in_threadpool(_logo_bytes, file)
    try:
        await run_in_threadpool(_write_logo, raw)
    except ValueError as e:
        logger.warning(f"Upload de logo rejeté : {e}")
        raise HTTPException(status_code=422, detail="Image illisible")

    await run_in_threadpool(_activate_custom_logo, db)
    logger.info("Logo personnalisé mis à jour et activé")
    await ws_manager.broadcast({"event": "settings_change", "has_custom_logo": True, "active_logo": "custom"})
    return {"has_custom_logo": True, "active_logo": "custom"}


@router.delete("/logo")
async def delete_logo(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Retire le logo personnalisé et repasse le réglage actif sur le logo par défaut."""
    await run_in_threadpool(_remove_custom_logo, db)
    logger.info("Logo personnalisé supprimé — retour au logo par défaut")
    await ws_manager.broadcast({"event": "settings_change", "has_custom_logo": False, "active_logo": "default"})
    return {"has_custom_logo": False, "active_logo": "default"}
