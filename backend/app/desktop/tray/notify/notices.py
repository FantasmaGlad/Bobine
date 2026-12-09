"""Notifications du plateau : préférence de chaque évènement et fil des évènements à montrer, lus au backend."""

from __future__ import annotations

import http.client
import json
import logging
import time
import urllib.error
import urllib.request
from collections.abc import Callable

from app.notifications.catalog import get_notice
from app.utils import log_once

from ..urls import NOTIFICATION_POLL_INTERVAL_SECONDS, _notification_events_url, _notifications_url

logger = logging.getLogger(__name__)

UNREACHABLE = (urllib.error.URLError, OSError, ValueError, http.client.HTTPException)


def _get_json(url: str):
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "BobineTray"})
    with urllib.request.urlopen(request, timeout=4) as response:
        return json.loads(response.read().decode("utf-8"))


class Notices:
    """Ce que le backend veut voir notifié depuis le démarrage du plateau."""

    def __init__(self, fetch: Callable[[str], object] = _get_json, clock: Callable[[], float] = time.time) -> None:
        self._fetch = fetch
        self._since = clock()
        self._after = 0

    def enabled(self, notice_id: str) -> bool:
        """Préférence enregistrée ; l'état par défaut du catalogue tant que le backend ne répond pas."""
        try:
            states = self._fetch(_notification_events_url())
        except UNREACHABLE as exc:
            logger.info("Préférence de notification illisible (%s), état par défaut : %s", notice_id, exc)
            return get_notice(notice_id).enabled
        return next(state["enabled"] for state in states if state["id"] == notice_id)

    def pending(self) -> list[dict]:
        """Évènements pas encore montrés ; repart du début quand le journal a été vidé."""
        feed = self._fetch(f"{_notifications_url()}?after={self._after}&since={self._since}")
        if feed["last_id"] < self._after:
            self._after = 0
            return []
        items = feed["items"]
        self._after = items[-1]["id"] if items else feed["last_id"]
        return items


def feed_loop(notify: Callable[[str, str], None], notices: Notices, wait: Callable[[float], object] = time.sleep) -> None:
    while True:
        wait(NOTIFICATION_POLL_INTERVAL_SECONDS)
        try:
            items = notices.pending()
        except UNREACHABLE as exc:
            log_once.failure(logger, "tray:notifications", "Fil des notifications illisible depuis le plateau : %s", exc)
            continue
        log_once.recovered(logger, "tray:notifications", "Fil des notifications de nouveau lisible depuis le plateau")
        for item in items:
            notify(f"Bobine — {item['title']}", item["detail"] or item["title"])
