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


def test_unreadable_configured_port_is_logged_once_then_recovers(monkeypatch, caplog):
    from app.config import settings
    from app.network import port

    with caplog.at_level(logging.INFO, logger=port.logger.name):
        monkeypatch.setattr(settings, "port", "not a port")
        assert [port.preferred_port() for _ in range(5)] == [port.DEFAULT_PORT] * 5
        monkeypatch.setattr(settings, "port", 4242)
        assert port.preferred_port() == 4242

    assert _levels(caplog) == ["WARNING", "INFO"]
    assert "not a port" in caplog.records[0].getMessage()


def test_unreachable_runtime_file_is_logged_once_then_recovers(monkeypatch, caplog, tmp_path):
    from app.network import port

    with caplog.at_level(logging.INFO, logger=port.logger.name):
        monkeypatch.setattr(port, "runtime_file", _boom)
        assert [port.read_runtime() for _ in range(5)] == [None] * 5
        monkeypatch.setattr(port, "runtime_file", lambda directory=None: tmp_path / "absent.json")
        assert port.read_runtime() is None

    assert _levels(caplog) == ["WARNING", "INFO"]
    assert "probe refused" in caplog.records[0].getMessage()


def test_unreadable_android_build_origin_is_logged_once(caplog):
    from app.host.deployment_profiles.android import AndroidHandler, logger

    with caplog.at_level(logging.INFO, logger=logger.name):
        assert [AndroidHandler().is_store_managed() for _ in range(5)] == [False] * 5

    assert _levels(caplog) == ["WARNING"]
    assert "direct installation assumed" in caplog.records[0].getMessage()


def test_display_watch_errors_are_logged_once_as_warnings(caplog):
    from app.desktop import native_displays

    with caplog.at_level(logging.DEBUG, logger=native_displays.logger.name):
        for line in ("first failure\n", "\n", "second failure\n"):
            native_displays.report_watch_error(line)

    assert [(r.levelname, r.getMessage()) for r in caplog.records] == [
        ("DEBUG", "Native display watch: first failure"),
        ("WARNING", "Native display watch reported an error: first failure"),
        ("DEBUG", "Native display watch: second failure"),
    ]


def test_display_watch_reads_the_error_output_of_the_helper(monkeypatch, caplog):
    import sys
    import threading

    from app.desktop import native_displays

    script = "import sys; sys.stderr.write('helper failure\\n')"
    monkeypatch.setattr(native_displays, "find_binary", lambda name: [sys.executable, "-c", script])
    with caplog.at_level(logging.WARNING, logger=native_displays.logger.name):
        process = native_displays.watch_native_displays(lambda: None)
        process.wait(timeout=30)
        for thread in threading.enumerate():
            if thread.name in ("bobine-display-events", "bobine-display-errors"):
                thread.join(timeout=30)

    assert [r.getMessage() for r in caplog.records] == ["Native display watch reported an error: helper failure"]


def test_display_watch_reads_the_error_output_in_bounded_pieces(monkeypatch):
    import sys
    import threading

    from app.desktop import native_displays

    script = f"import sys; sys.stderr.write('x' * {native_displays.MAX_LOGGED_CHARS * 50})"
    received: list[int] = []
    monkeypatch.setattr(native_displays, "find_binary", lambda name: [sys.executable, "-c", script])
    monkeypatch.setattr(native_displays, "report_watch_error", lambda line: received.append(len(line)))
    process = native_displays.watch_native_displays(lambda: None)
    process.wait(timeout=30)
    for thread in threading.enumerate():
        if thread.name in ("bobine-display-events", "bobine-display-errors"):
            thread.join(timeout=30)

    assert sum(received) == native_displays.MAX_LOGGED_CHARS * 50
    assert max(received) <= native_displays.MAX_LOGGED_CHARS + 1
