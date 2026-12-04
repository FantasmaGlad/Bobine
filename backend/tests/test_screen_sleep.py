import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

import logging

from starlette.testclient import TestClient

from app.hardware.screen_sleep import android, registry, rules
from app.main import app

FOUR_HOURS_MS = 4 * 60 * 60 * 1000


def test_disabled_or_missing_timeout_needs_nothing():
    for timeout in (None, -1, 0):
        assert rules.report(timeout, False) == {"supported": True, "turn_off_after_minutes": None, "status": "ok"}


def test_timeout_without_permission_asks_for_the_system_setting():
    assert rules.report(FOUR_HOURS_MS, False) == {"supported": True, "turn_off_after_minutes": 240, "status": "action"}


def test_timeout_with_permission_is_disabled_by_bobine():
    assert rules.report(FOUR_HOURS_MS, True)["status"] == "auto"


def test_short_timeout_rounds_up_to_one_minute():
    assert rules.turn_off_minutes(1_000) == 1


def test_other_systems_report_unsupported(monkeypatch):
    monkeypatch.setattr(registry, "detected", lambda: ["linux"])
    assert registry.diagnose() == rules.unsupported()


def test_android_reading_feeds_the_report(monkeypatch):
    monkeypatch.setattr(registry, "detected", lambda: ["android", "linux"])
    monkeypatch.setattr(android, "read", lambda: (FOUR_HOURS_MS, False))
    assert registry.diagnose()["status"] == "action"


def test_android_reading_failure_is_logged(monkeypatch, caplog):
    def broken():
        raise RuntimeError("no bridge")

    monkeypatch.setattr(registry, "detected", lambda: ["android"])
    monkeypatch.setattr(android, "read", broken)
    with caplog.at_level(logging.WARNING, logger=registry.logger.name):
        assert registry.diagnose() == rules.unsupported()
    assert "no bridge" in caplog.text


def test_route_answers_with_the_diagnostic(monkeypatch):
    monkeypatch.setattr(registry, "detected", lambda: ["android"])
    monkeypatch.setattr(android, "read", lambda: (FOUR_HOURS_MS, True))
    answer = TestClient(app).get("/api/settings/screen-sleep")
    assert answer.status_code == 200
    assert answer.json() == {"supported": True, "turn_off_after_minutes": 240, "status": "auto"}
