"""Sonde native des écrans (`bobine-devices displays`) : lecture ponctuelle, et surveillance qui réveille la boucle à chaque branchement."""

from __future__ import annotations

import logging
import subprocess
import threading
from typing import Callable

from app.desktop.monitors import Monitor, parse_native_displays
from app.devices.sidecar import find_binary
from app.process.spawn import hidden_console_kwargs

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 5


def native_monitors(profile: str) -> list[Monitor] | None:
    """Écrans actifs lus par le composant natif ; None s'il est absent ou en échec (l'appelant garde sa sonde de repli)."""
    command = find_binary(profile)
    if not command:
        return None
    try:
        result = subprocess.run([*command, "displays"], capture_output=True, text=True, timeout=TIMEOUT_SECONDS,
                                check=False, **hidden_console_kwargs())
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.warning(f"Native display probe failed: {exc}")
        return None
    monitors = parse_native_displays(result.stdout)
    if monitors is None:
        logger.warning(f"Native display probe unreadable (code {result.returncode}): {result.stdout[:200]}")
    return monitors


def watch_native_displays(on_event: Callable[[], None]) -> subprocess.Popen | None:
    """Lance `bobine-devices displays --watch` et appelle `on_event` à chaque changement signalé ; None si le composant est absent."""
    command = find_binary("desktop")
    if not command:
        return None
    try:
        process = subprocess.Popen([*command, "displays", "--watch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True, **hidden_console_kwargs())
    except OSError as exc:
        logger.warning(f"Native display watch unavailable: {exc}")
        return None

    def _relay() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            if len(line) <= MAX_LINE_CHARS:
                on_event()
        logger.info("Native display watch stopped; periodic polling only")

    threading.Thread(target=_relay, daemon=True, name="bobine-display-events").start()
    return process


MAX_LINE_CHARS = 64 * 1024
