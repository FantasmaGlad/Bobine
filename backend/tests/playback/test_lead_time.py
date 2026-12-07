import logging

import pytest

from app.playback import lead
from app.utils import log_once


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    monkeypatch.setattr(log_once, "_failing", set())


@pytest.mark.parametrize(("screens", "expected"), [(0, 0.0), (1, 0.0), (2, 150.0), (5, 150.0)])
def test_lead_applies_from_two_screens(screens, expected):
    assert lead.lead_ms(lambda channel: screens, "cable", 150.0) == expected


def test_unreadable_screen_count_starts_without_lead_and_is_logged_once(caplog):
    def boom(channel):
        raise RuntimeError("socket registry closed")

    with caplog.at_level(logging.INFO, logger=lead.logger.name):
        results = [lead.lead_ms(boom, "cable", 150.0) for _ in range(10)]
        lead.lead_ms(lambda channel: 2, "cable", 150.0)

    assert results == [0.0] * 10
    assert [record.levelname for record in caplog.records] == ["WARNING", "INFO"]
    assert "socket registry closed" in caplog.records[0].getMessage()
