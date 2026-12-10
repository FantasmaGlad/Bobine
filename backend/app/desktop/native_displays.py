"""Native display probe (`bobine-devices displays`): one-off read, and watch that wakes the loop at every plug."""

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
    """Active displays read by the native component; None when it is missing or failed (the caller keeps its fallback probe)."""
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
    """Run `bobine-devices displays --watch` and call `on_event` at every reported change; None when the component is missing."""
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
