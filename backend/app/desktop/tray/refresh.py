"""Tray menu kept up to date: it redraws when the text or the state of an entry changes."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

from app.desktop import system
from app.utils import log_once

logger = logging.getLogger(__name__)

MENU_REFRESH_INTERVAL_SECONDS = 2.0


def rendered(menu) -> tuple:
    return tuple((item.text, item.enabled, item.visible) for item in menu.items)


def refresh_once(icon, shown: tuple | None) -> tuple:
    """Redraw the menu when what it would show differs from `shown`; return what it shows."""
    current = rendered(icon.menu)
    if current != shown:
        system.current().on_ui_thread(icon.update_menu)
    return current


def refresh_loop(icon, wait: Callable[[float], object] = time.sleep) -> None:
    shown = None
    while True:
        wait(MENU_REFRESH_INTERVAL_SECONDS)
        try:
            shown = refresh_once(icon, shown)
        except Exception as exc:
            log_once.failure(logger, "tray:menu", "Menu du plateau non rafraîchi : %s", exc)
        else:
            log_once.recovered(logger, "tray:menu", "Menu du plateau de nouveau rafraîchi")
