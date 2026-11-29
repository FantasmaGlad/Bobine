"""Sonde native des écrans (`bobine-devices displays`, Windows et macOS) : position, dalle intégrée ou écran externe."""

from __future__ import annotations

import logging
import subprocess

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
