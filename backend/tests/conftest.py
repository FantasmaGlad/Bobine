import contextlib
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
SYSTEM_TEMP = Path(tempfile.gettempdir())
DATA_ROOT = Path(tempfile.mkdtemp(prefix="bobine-tests-"))
DATA_DIRS = (
    "media", "watch", "thumbnails", "backgrounds", "backgrounds_watch", "visuals", "visuals_watch", "audio",
    "audio_watch", "radio", "radio_covers", "radio_announcements", "radio_watch", "branding", "logs", "subtitles",
)
os.environ.setdefault("BOBINE_MDNS", "0")
os.environ["XDG_CONFIG_HOME"] = str(DATA_ROOT / "xdg-config")
DATABASE = DATA_ROOT / "database.db"
os.environ["BOBINE_DATABASE_URL"] = f"sqlite:///{DATABASE}"
for _name in DATA_DIRS:
    os.environ[f"BOBINE_{_name.upper()}_DIR"] = str(DATA_ROOT / _name)


def pytest_configure(config):
    if getattr(config.option, "basetemp", None) is None:
        config.option.basetemp = SYSTEM_TEMP / "pytest-bobine"


def pytest_unconfigure(config):
    shutil.rmtree(DATA_ROOT, ignore_errors=True)


@pytest.fixture(autouse=True)
def _no_pending_config_mirror():

    def cancel() -> None:
        from app import config_mirror

        with config_mirror._mirror_lock:
            timer, config_mirror._mirror_timer = config_mirror._mirror_timer, None
        if timer is not None:
            timer.cancel()

    cancel()
    yield
    cancel()


def _media_work_finished() -> None:
    """Rend la main quand toutes les voies du pool média sont tenues à la fois et que sa file est vide."""
    from app.utils.executors import MediaPriority, media_executor

    lanes = media_executor.max_workers
    idle = threading.Event()

    def note_idle() -> None:
        if not media_executor.state()["queued"]:
            idle.set()

    while not idle.is_set():
        gate = threading.Barrier(lanes, action=note_idle)
        for held in [media_executor.submit(MediaPriority.IMPORT, gate.wait) for _ in range(lanes)]:
            held.result()


def _fresh_database() -> None:
    from app.database import engine, init_db

    _media_work_finished()
    engine.dispose()
    for suffix in ("", "-wal", "-shm"):
        Path(f"{DATABASE}{suffix}").unlink(missing_ok=True)
    init_db()


@pytest.fixture(scope="module")
def own_database():
    _fresh_database()
    yield _fresh_database
    _fresh_database()


def _has_tables() -> bool:
    if not DATABASE.exists():
        return False
    with contextlib.closing(sqlite3.connect(DATABASE)) as connection:
        return connection.execute("select count(*) from sqlite_master").fetchone()[0] > 0


@pytest.fixture(autouse=True, scope="module")
def _session_database_outlives_the_module():
    had_tables = _has_tables()
    yield
    assert not had_tables or _has_tables(), "ce module a supprimé la base de la session : demander la fixture own_database"


@pytest.fixture()
def recorder(monkeypatch):
    from app import cli
    from cli_support import Recorder

    rec = Recorder({
        ("GET", "/api/health"): {"status": "ok"},
        ("GET", "/api/outputs"): [{"id": "cable", "label": "Câblé", "mode": "kiosk", "playback": {"state": "waiting"}, "radio": {"state": "idle"}}],
        ("GET", "/api/diagnostics/system"): {"status": "warning", "checks": [], "problems": [
            {"code": "port_fallback", "severity": "warning", "message": "port", "remedy": "libérer"},
        ]},
        ("GET", "/api/logs"): {"entries": [], "truncated": False},
        ("POST", "/api/config/apply"): {"applied": False, "changes": {}, "skipped": [], "restart_required": []},
        ("GET", "/api/updates/check"): {"has_update": False, "current_version": "5.1.0"},
    })
    monkeypatch.setattr(cli.Client, "request", lambda self, method, path, **kw: rec(self, method, path, **kw))
    monkeypatch.setenv("BOBINE_PORT", "1903")
    return rec


@pytest.fixture()
def library():
    from config_seed import clean, seed

    seed()
    yield
    clean()


@pytest.fixture()
def single_names(library):
    from config_seed import drop_twin

    drop_twin()
