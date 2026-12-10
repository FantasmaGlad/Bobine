"""Quick actions of the system tray menu: state, pause, resume and stop of playback."""
from __future__ import annotations

import http.client
import json
import logging
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable

from app.outputs import OUTPUTS

from . import texts

logger = logging.getLogger(__name__)

TARGETS = tuple((kind, output.id) for kind in ("playback", "radio") for output in OUTPUTS)
STATE_TTL_SECONDS = 1.5
HTTP_TIMEOUT_SECONDS = 3.0

Transport = Callable[[str, str, float], dict | list | None]


def _http(method: str, url: str, timeout: float = HTTP_TIMEOUT_SECONDS) -> dict | list | None:
    request = urllib.request.Request(url, method=method, data=b"{}" if method == "POST" else None,
                                     headers={"Accept": "application/json", "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
    return json.loads(raw) if raw else None


STATES_PATH = "/api/outputs"


def _action_path(kind: str, target: str, action: str) -> str:
    return f"/api/outputs/{target}/{kind}/{action}"


def _states_of(payload: list | None) -> dict[tuple[str, str], str | None]:
    outputs = {output.get("id"): output for output in payload or [] if isinstance(output, dict)}
    result: dict[tuple[str, str], str | None] = {}
    for kind, target in TARGETS:
        state = (outputs.get(target, {}).get(kind) or {}).get("state")
        result[(kind, target)] = state if isinstance(state, str) else "idle"
    return result


class Controls:
    """State cached for a few moments (the menu redraws several times when it opens) and quick actions."""

    def __init__(self, admin_url: Callable[[], str], transport: Transport = _http, clock: Callable[[], float] = time.monotonic,
                 say: Callable[..., str] = texts.french) -> None:
        self._admin_url, self._transport, self._clock, self._say = admin_url, transport, clock, say
        self._lock = threading.Lock()
        self._cache: tuple[float, dict[tuple[str, str], str | None]] | None = None

    def states(self) -> dict[tuple[str, str], str | None]:
        """State of every output; `None` when the backend does not answer."""
        with self._lock:
            if self._cache and self._clock() - self._cache[0] < STATE_TTL_SECONDS:
                return self._cache[1]
        try:
            result = _states_of(self._transport("GET", self._admin_url() + STATES_PATH, HTTP_TIMEOUT_SECONDS))
        except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException):
            result = dict.fromkeys(TARGETS)
        with self._lock:
            self._cache = (self._clock(), result)
        return result

    def invalidate(self) -> None:
        with self._lock:
            self._cache = None

    def label(self, kind: str, target: str, name: str) -> str:
        """Menu label of an output: its name, its state and the action offered."""
        state = self.states().get((kind, target))
        if state is None:
            return self._say("output_offline", name=name)
        shown = self._say(f"state_{state}") if f"state_{state}" in texts.TEXTS else state
        action = self.next_action(state)
        return self._say(f"output_{action}" if action else "output_state", name=name, state=shown)

    @staticmethod
    def next_action(state: str | None) -> str | None:
        """`pause` during playback, `play` during a pause, nothing otherwise."""
        return {"playing": "pause", "paused": "play"}.get(state or "")

    def toggle(self, kind: str, target: str) -> bool:
        """Pause an output that plays, resume one that is paused; false when nothing was sent or the request failed."""
        self.invalidate()
        action = self.next_action(self.states().get((kind, target)))
        if action is None:
            return False
        ok = self._send(kind, target, action)
        self.invalidate()
        return ok

    def stop_all(self) -> int:
        """Stop playback and radio of every output; return the count of accepted stops (one failure does not prevent the others)."""
        accepted = sum(self._send(kind, target, "stop") for kind, target in TARGETS)
        self.invalidate()
        return accepted

    def _send(self, kind: str, target: str, action: str) -> bool:
        try:
            self._transport("POST", self._admin_url() + _action_path(kind, target, action), HTTP_TIMEOUT_SECONDS)
            return True
        except urllib.error.HTTPError as exc:
            logger.info("Action rapide %s %s %s refusée : %s", kind, target, action, exc.code)
        except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as exc:
            logger.info("Action rapide %s %s %s impossible : %s", kind, target, action, exc)
        return False


UPDATE_NOTIFICATION_MAX_AGE_SECONDS = 600


def should_notify_update_outcome(status: dict, last_notified_started_at, now: float | None = None) -> bool:
    """True for a recent outcome (finished or failed), never notified and not acknowledged in the interface."""
    started_at = status.get("started_at")
    if status.get("step") not in ("done", "failed") or started_at is None:
        return False
    if started_at == last_notified_started_at or status.get("acknowledged_started_at") == started_at:
        return False
    finished_at = status.get("updated_at") or started_at
    return (time.time() if now is None else now) - finished_at <= UPDATE_NOTIFICATION_MAX_AGE_SECONDS
