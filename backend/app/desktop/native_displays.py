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
        logger.warning(f"Sonde native des écrans en échec : {exc}")
        return None
    monitors = parse_native_displays(result.stdout)
    if monitors is None:
        logger.warning(f"Sonde native des écrans illisible (code {result.returncode}) : {result.stdout[:200]}")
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
        logger.warning(f"Surveillance native des écrans indisponible : {exc}")
        return None

    def _relay() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            if len(line) <= MAX_LINE_CHARS:
                on_event()
        logger.info("Surveillance native des écrans arrêtée ; sondage périodique seul")

    threading.Thread(target=_relay, daemon=True, name="bobine-display-events").start()
    return process


MAX_LINE_CHARS = 64 * 1024
