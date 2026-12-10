import importlib
import io
import json
import sys
import types
import urllib.request

import pytest

from app.desktop.tray.notify import notices as tray_notices
from app.desktop.tray.notify.notices import Notices
from app.desktop.tray.texts import Language
from app.notifications.catalog import CATALOG
from app.utils import log_once

EVENTS_URL = "http://x/api/notifications/events"
STARTED = 1796800000.5


class Backend:

    def __init__(self):
        self.asked, self.down, self.states, self.feeds = [], False, {}, []

    def __call__(self, url):
        self.asked.append(url)
        if self.down:
            raise OSError("refusé")
        if url == EVENTS_URL:
            return [{"id": notice.id, "enabled": self.states.get(notice.id, notice.enabled)} for notice in CATALOG]
        return self.feeds.pop(0)


@pytest.fixture()
def backend(monkeypatch):
    monkeypatch.setattr(tray_notices, "_notifications_url", lambda: "http://x/api/notifications")
    monkeypatch.setattr(tray_notices, "_notification_events_url", lambda: EVENTS_URL)
    return Backend()


@pytest.fixture()
def notices(backend):
    return Notices(backend, lambda: STARTED)


def item(row_id, title="Import en échec", detail="cours.mp4"):
    return {"id": row_id, "timestamp": "2026-12-09T10:00:00", "event": "import_failed", "title": title, "detail": detail}


def test_the_tray_reads_the_preference_of_an_event(notices, backend):
    backend.states = {"port_fallback": False, "update_available": True}
    assert (notices.enabled("port_fallback"), notices.enabled("update_available"), notices.enabled("update_failed")) == (False, True, True)


def test_without_the_backend_an_event_keeps_its_default_state(notices, backend):
    backend.down = True
    assert [notices.enabled(notice.id) for notice in CATALOG] == [notice.enabled for notice in CATALOG]


def test_the_tray_asks_for_what_happened_since_it_started_then_for_what_follows(notices, backend):
    backend.feeds = [{"items": [item(4), item(7)], "last_id": 9}, {"items": [], "last_id": 12}, {"items": [item(15)], "last_id": 15}]
    shown = [[entry["id"] for entry in notices.pending()] for _ in range(3)]
    assert shown == [[4, 7], [], [15]]
    assert backend.asked == [
        f"http://x/api/notifications?after=0&since={STARTED}",
        f"http://x/api/notifications?after=7&since={STARTED}",
        f"http://x/api/notifications?after=12&since={STARTED}",
    ]


def test_the_tray_starts_over_when_the_activity_log_was_emptied(notices, backend):
    backend.feeds = [{"items": [item(40)], "last_id": 40}, {"items": [], "last_id": 2}, {"items": [item(2)], "last_id": 2}]
    shown = [[entry["id"] for entry in notices.pending()] for _ in range(3)]
    assert shown == [[40], [], [2]]
    assert backend.asked[-1] == f"http://x/api/notifications?after=0&since={STARTED}"


def stop_after(count):
    waits = []

    def wait(seconds):
        waits.append(seconds)
        if len(waits) > count:
            raise StopIteration

    return waits, wait


def test_the_tray_shows_each_event_of_the_feed_once(notices, backend):
    backend.feeds = [{"items": [item(1), item(2, "Espace disque faible", None)], "last_id": 2}, {"items": [], "last_id": 2}]
    shown, (waits, wait) = [], stop_after(2)
    with pytest.raises(StopIteration):
        tray_notices.feed_loop(lambda title, message: shown.append((title, message)), notices, wait)
    assert shown == [("Bobine — Import en échec", "cours.mp4"), ("Bobine — Espace disque faible", "Espace disque faible")]
    assert waits == [tray_notices.NOTIFICATION_POLL_INTERVAL_SECONDS] * 3


def test_an_unreadable_feed_is_logged_once_and_read_again(notices, backend, caplog):
    backend.down = True
    shown, (_, wait) = [], stop_after(3)
    log_once._failing.discard("tray:notifications")
    with caplog.at_level("WARNING", logger=tray_notices.logger.name), pytest.raises(StopIteration):
        tray_notices.feed_loop(lambda title, message: shown.append(title), notices, wait)
    assert (shown, len(backend.asked), caplog.text.count("refusé")) == ([], 3, 1)
    log_once._failing.discard("tray:notifications")


@pytest.fixture()
def tray_updates(monkeypatch):
    monkeypatch.setitem(sys.modules, "pystray", types.SimpleNamespace())
    monkeypatch.delitem(sys.modules, "app.desktop.tray.notify.updates", raising=False)
    yield importlib.import_module("app.desktop.tray.notify.updates")
    sys.modules.pop("app.desktop.tray.notify.updates", None)


class Icon:

    def __init__(self):
        self.notified = []

    def notify(self, message, title):
        self.notified.append((title, message))


def test_a_notification_of_the_tray_is_shown_only_when_its_event_is_enabled(tray_updates, notices, backend, caplog):
    icon = Icon()
    backend.states = {"update_failed": False}
    with caplog.at_level("INFO", logger=tray_updates.logger.name):
        tray_updates._notify_if_enabled(icon, notices, "update_installed", "Bobine — Mise à jour installée", "7.1.0")
        tray_updates._notify_if_enabled(icon, notices, "update_failed", "Bobine — Échec de la mise à jour", "réseau")
    assert icon.notified == [("Bobine — Mise à jour installée", "7.1.0")]
    assert "non montrée : update_failed" in caplog.text


def test_a_disabled_fallback_port_notice_is_not_shown(tray_updates, notices, backend, monkeypatch):
    icon = Icon()
    backend.states = {"port_fallback": False}
    monkeypatch.setattr(tray_updates, "read_runtime", lambda: {"port": 1904, "fallback": True, "preferred": 1903})
    tray_updates._port_fallback_notice(icon, Language(lambda: {"ui_language": "fr"}, lambda: 0.0), notices)
    assert icon.notified == []


def test_a_version_that_becomes_available_is_announced_once(tray_updates, monkeypatch):
    answers = [{"has_update": False, "latest_version": "7.0.1"}, {"has_update": True, "latest_version": "7.1.0"},
               {"has_update": True, "latest_version": "7.1.0"}, {"has_update": True, "latest_version": "7.2.0"}]
    monkeypatch.setattr(urllib.request, "urlopen", lambda request, timeout: io.BytesIO(json.dumps(answers.pop(0)).encode()))
    monkeypatch.setattr(tray_updates, "_update_state", {"has_update": False, "latest_version": None, "download_url": None})
    announced = []
    for _ in range(4):
        tray_updates._check_for_update_once(announced.append)
    assert announced == ["7.1.0", "7.2.0"]


@pytest.mark.parametrize(("language", "enabled", "shown"), [
    ("fr", True, [("Bobine — Mise à jour disponible", "La version 7.1.0 est disponible.")]),
    ("en", True, [("Bobine — Update available", "Version 7.1.0 is available.")]),
    ("fr", False, []),
])
def test_an_available_update_is_notified_when_its_event_is_enabled(tray_updates, notices, backend, monkeypatch, language, enabled, shown):
    icon = Icon()
    backend.states = {"update_available": enabled}
    monkeypatch.setattr(tray_updates, "is_backend_running", lambda: True)
    monkeypatch.setattr(tray_updates, "_check_for_update_once", lambda announce: announce("7.1.0"))

    def stop(seconds):
        raise StopIteration

    monkeypatch.setattr(tray_updates.time, "sleep", stop)
    with pytest.raises(StopIteration):
        tray_updates._update_poll_loop(icon, Language(lambda: {"ui_language": language}, lambda: 0.0), notices)
    assert icon.notified == shown
