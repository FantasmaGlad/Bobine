import asyncio
import logging

import psutil
import pytest

from app.api.routes import updates
from app.devices import topology
from app.host import health
from app.utils import log_once


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    monkeypatch.setattr(log_once, "_failing", set())


def _boom(*args, **kwargs):
    raise RuntimeError("probe refused")


def _levels(caplog):
    return [record.levelname for record in caplog.records]


def test_unreadable_process_list_is_logged_once_then_recovers(monkeypatch, caplog):
    with caplog.at_level(logging.INFO, logger=health.logger.name):
        monkeypatch.setattr(psutil, "process_iter", _boom)
        assert [health.kiosk_process_alive() for _ in range(5)] == ["unknown"] * 5
        monkeypatch.setattr(psutil, "process_iter", lambda attrs: iter(()))
        assert health.kiosk_process_alive() == "down"

    assert _levels(caplog) == ["WARNING", "INFO"]
    assert "probe refused" in caplog.records[0].getMessage()


def test_unreadable_network_interfaces_are_logged_once_then_recover(monkeypatch, caplog):
    with caplog.at_level(logging.INFO, logger=topology.logger.name):
        monkeypatch.setattr(psutil, "net_if_stats", _boom)
        assert [topology.ethernet_interfaces() for _ in range(5)] == [[]] * 5
        monkeypatch.setattr(psutil, "net_if_stats", lambda: {})
        assert topology.ethernet_interfaces() == []

    assert _levels(caplog) == ["WARNING", "INFO"]


class _Store:
    def __init__(self):
        self.fail = True

    def store_update_status(self):
        if self.fail:
            raise RuntimeError("probe refused")
        return {"state": "up_to_date"}


def test_unreadable_store_state_is_logged_once_then_recovers(caplog):
    store = _Store()

    with caplog.at_level(logging.INFO, logger=updates.logger.name):
        failed = [asyncio.run(updates._store_report(store, {}))["store"]["state"] for _ in range(3)]
        store.fail = False
        recovered = asyncio.run(updates._store_report(store, {}))["store"]["state"]

    assert failed == ["unavailable"] * 3
    assert recovered == "up_to_date"
    assert _levels(caplog) == ["WARNING", "INFO"]
