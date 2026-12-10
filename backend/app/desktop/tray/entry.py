"""Point d'entrée du plateau de Bobine (bureau Windows, macOS, Linux)."""

from __future__ import annotations

import functools
import logging
import sys
import threading
import webbrowser

import pystray

from .display import _open_initial_displays, _start_displays, kiosk_windows
from .icon import _fetch_settings, _load_icon_image
from .install import _ensure_desktop_shortcut, _ensure_launch_agent_macos
from .menu import _build_menu
from .notify.notices import Notices, feed_loop
from .refresh import refresh_loop
from .supervisor import BackendSupervisor, _acquire_single_instance_lock, _backend_command, is_backend_running
from .texts import Language
from .notify.updates import _notify_best_effort, _port_fallback_notice, _update_poll_loop, _update_status_poll_loop
from .urls import _admin_url

logger = logging.getLogger(__name__)


def _background(target, name: str, *args) -> None:
    threading.Thread(target=target, args=args, daemon=True, name=name).start()


def run() -> None:
    """Point d'entrée — `python -m app.desktop.tray.entry` en développement, et l'exécutable `BobineTray.exe` une fois empaqueté."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if is_backend_running():
        logger.info("Bobine est déjà actif en arrière-plan. Ouverture de l'interface web.")
        webbrowser.open(_admin_url())
        return
    if not _acquire_single_instance_lock():
        logger.info("Une autre instance de BobineTray supervise déjà le démarrage du backend "
                    "— ouverture de l'interface web sans lancer de doublon.")
        webbrowser.open(_admin_url())
        return
    kiosk_windows.remove_abandoned()
    _ensure_launch_agent_macos()
    _ensure_desktop_shortcut()
    supervisor = BackendSupervisor(_backend_command())
    supervisor.start()
    if "--startup" not in sys.argv and "--minimized" not in sys.argv:
        _background(_open_initial_displays, "bobine-open-displays")
    orchestrator, watcher = _start_displays()
    say = Language(_fetch_settings)
    icon = pystray.Icon("bobine", _load_icon_image(), "Bobine", menu=_build_menu(supervisor, orchestrator, watcher, say))
    notices = Notices()
    _background(_update_poll_loop, "bobine-tray-update-check", icon, say, notices)
    _background(_port_fallback_notice, "bobine-tray-port-notice", icon, say, notices)
    _background(_update_status_poll_loop, "bobine-tray-update-status", icon, say, notices)
    _background(feed_loop, "bobine-tray-notifications", functools.partial(_notify_best_effort, icon), notices)
    _background(refresh_loop, "bobine-tray-menu", icon)
    icon.run()


if __name__ == "__main__":
    run()
