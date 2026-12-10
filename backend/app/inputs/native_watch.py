"""Relay of the native inputs: run `bobine-devices inputs` and broadcast every press to the screens of this machine."""

from __future__ import annotations

import logging
import subprocess
import threading
from typing import Callable

from app.devices.sidecar import find_binary
from app.inputs.native import MAX_LINE_CHARS, failure_for, message_for
from app.process.spawn import hidden_console_kwargs

logger = logging.getLogger(__name__)

STOP_TIMEOUT_SECONDS = 2.0

_process: subprocess.Popen | None = None


def _relay(process: subprocess.Popen, send: Callable[[dict], None]) -> None:
    assert process.stdout is not None
    for line in process.stdout:
        text = line[: MAX_LINE_CHARS + 1].strip()
        failure = failure_for(text)
        if failure is not None:
            logger.warning("Lecture native des entrées : %r", failure)
            continue
        message = message_for(text)
        if message is not None:
            send(message)
    code = process.wait()
    if code == 0:
        logger.info("Lecture native des entrées arrêtée")
    else:
        logger.info("Lecture native des entrées indisponible sur ce système (code %s) : navigateur seul", code)


def start(profile: str, send: Callable[[dict], None]) -> bool:
    """Start the relay when the native component is present; False otherwise (the browser stays the only path)."""
    global _process
    command = find_binary(profile)
    if not command or _process is not None:
        return False
    try:
        _process = subprocess.Popen([*command, "inputs"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, text=True, **hidden_console_kwargs())
    except OSError as exc:
        logger.warning("Lecture native des entrées impossible : %s", exc)
        return False
    threading.Thread(target=_relay, args=(_process, send), daemon=True, name="bobine-native-inputs").start()
    return True


def stop() -> None:
    """Close the standard input of the component, which stops; bounded wait then forced stop."""
    global _process
    process, _process = _process, None
    if process is None:
        return
    try:
        if process.stdin:
            process.stdin.close()
        process.wait(timeout=STOP_TIMEOUT_SECONDS)
    except (OSError, subprocess.TimeoutExpired):
        process.kill()
