"""Diffusion du mode d'affichage aux écrans."""

import logging

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.outputs import WIRED_OUTPUT
from app.events.ws_manager import manager as ws_manager

from app.settings.values import read_settings

logger = logging.getLogger(__name__)


async def broadcast_display_mode(db: Session) -> str:
    """Diffuse le mode effectif à tous les écrans (frontend : `settings_change` et `display_mode_change`, déjà consommés par AppSettingsContext)."""
    snapshot = await run_in_threadpool(read_settings, db)
    mode = snapshot["wired_display_mode"]
    await ws_manager.broadcast({
        "event": "settings_change",
        "theme": snapshot["theme"],
        "theme_mode": snapshot["theme_mode"],
        "language": snapshot["language"],
        "has_custom_logo": snapshot["has_custom_logo"],
        "active_logo": snapshot["active_logo"],
        "wired_display_mode": mode,
    })
    await ws_manager.broadcast({"event": "display_mode_change", "channel": WIRED_OUTPUT.id, "mode": mode})
    return mode
