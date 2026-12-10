"""Écrans au lancement : kiosque, projecteur, mise en veille empêchée pendant la projection."""

from __future__ import annotations

import json
import logging
import threading
import time
import urllib.request
import webbrowser

from app.desktop import system
from app.desktop.kiosk_windows import KioskWindows
from app.desktop.displays import REPORT_REFRESH_SECONDS, DisplayOrchestrator, DisplayWatcher
from app.desktop.monitors import external_monitors, list_monitors
from app.desktop.projector import ProjectorWindow

from .supervisor import is_backend_running
from .urls import _admin_url, _display_state_url, _grid_url, _kiosk_url, _projector_url

logger = logging.getLogger(__name__)


kiosk_windows = KioskWindows(lambda url, arguments, profile_dir: system.current().launch_kiosk(url, arguments, profile_dir))


def launch_kiosk_browser(url: str | None = None) -> None:
    """Ouvre le kiosque dans un profil jetable, sinon dans le navigateur par défaut."""
    target_url = url or _kiosk_url()
    if not kiosk_windows.open(target_url):
        webbrowser.open(target_url)


def _get_wired_display_mode() -> str:
    try:
        req = urllib.request.Request(f"{_admin_url()}/api/settings", headers={"User-Agent": "BobineTray"})
        with urllib.request.urlopen(req, timeout=2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("wired_display_mode", "headless")
    except Exception as exc:
        logger.debug("Wired display mode unreadable, no display selected: %s", exc)
        return "headless"


def _open_initial_displays(timeout_seconds: float = 20.0) -> None:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        if is_backend_running():
            has_external = bool(external_monitors(list_monitors()))
            mode = _get_wired_display_mode()
            logger.info(
                f"Backend ready: wired display mode {mode}, external display detected: {has_external}"
            )
            if has_external or mode == "dual_screen":
                webbrowser.open(_grid_url() if mode == "dual_screen" else _admin_url())
                if not has_external and mode == "dual_screen":
                    logger.info("Dual display mode without an external display: waiting for a projector")
            else:
                logger.info("Standalone mode (no external display): Administration + Kiosk")
                webbrowser.open(_admin_url())
                launch_kiosk_browser(_kiosk_url())
            return
        time.sleep(0.5)
    logger.warning("Backend wait timed out: default opening")
    webbrowser.open(_admin_url())
    launch_kiosk_browser(_kiosk_url())


def _keep_awake_while_projecting(process) -> None:
    system.current().keep_awake_while(process)


def _start_displays() -> tuple[DisplayOrchestrator, DisplayWatcher]:
    orchestrator = DisplayOrchestrator(
        _display_state_url,
        ProjectorWindow(_projector_url, after_launch=_keep_awake_while_projecting),
        ready_check=is_backend_running,
    )
    watcher = DisplayWatcher(orchestrator.handle_change)
    watcher.start()

    def refresh_loop() -> None:
        while True:
            time.sleep(REPORT_REFRESH_SECONDS)
            orchestrator.refresh_report()

    threading.Thread(target=refresh_loop, daemon=True, name="bobine-display-refresh").start()
    return orchestrator, watcher
