import logging

import pytest

from app.utils import log_once
from app.storage.watch._polling_observer import FileSystemEventHandler, PollingObserver

logger = logging.getLogger("tests.log_once")


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    monkeypatch.setattr(log_once, "_failing", set())


def test_ten_failures_give_one_warning_and_one_recovery(caplog):
    with caplog.at_level(logging.INFO, logger=logger.name):
        for attempt in range(10):
            log_once.failure(logger, "probe", "probe failed (%s)", attempt)
        log_once.recovered(logger, "probe", "probe back")
        log_once.recovered(logger, "probe", "probe back")

    assert [(record.levelname, record.getMessage()) for record in caplog.records] == [
        ("WARNING", "probe failed (0)"),
        ("INFO", "probe back"),
    ]


def test_healthy_probe_logs_nothing(caplog):
    with caplog.at_level(logging.INFO, logger=logger.name):
        log_once.recovered(logger, "probe", "probe back")

    assert caplog.records == []


def test_keys_are_independent(caplog):
    with caplog.at_level(logging.INFO, logger=logger.name):
        log_once.failure(logger, "first", "first failed")
        log_once.failure(logger, "second", "second failed")

    assert [record.getMessage() for record in caplog.records] == ["first failed", "second failed"]


class _Recorder(FileSystemEventHandler):
    def __init__(self):
        self.created = []

    def on_created(self, event):
        self.created.append(event.src_path)


def test_watcher_survives_a_folder_missing_at_start_and_reports_it_once(tmp_path, monkeypatch, caplog):
    folder = tmp_path / "watched"
    observer = PollingObserver()
    recorder = _Recorder()
    observer._watches.append((recorder, str(folder)))
    waits = iter([False, False, False, True])
    steps = [lambda: None, folder.mkdir, lambda: (folder / "clip.mp4").write_bytes(b"")]

    def wait(_seconds):
        stop = next(waits)
        if not stop:
            steps.pop(0)()
        if stop:
            observer._stop_event.set()
        return stop

    monkeypatch.setattr(observer._stop_event, "wait", wait)

    with caplog.at_level(logging.INFO, logger="app.storage.watch._polling_observer"):
        observer._run()

    assert recorder.created == [str(folder / "clip.mp4")]
    assert [record.levelname for record in caplog.records] == ["WARNING", "INFO"]
