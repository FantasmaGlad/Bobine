import os
import shutil
import sys
import tempfile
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
os.environ["BOBINE_DATABASE_URL"] = f"sqlite:///{DATA_ROOT / 'database.db'}"
for _name in DATA_DIRS:
    os.environ[f"BOBINE_{_name.upper()}_DIR"] = str(DATA_ROOT / _name)


def pytest_configure(config):
    if getattr(config.option, "basetemp", None) is None:
        config.option.basetemp = SYSTEM_TEMP / "pytest-bobine"
    config.addinivalue_line("markers", "recent_stack: banc qui exige le client de test de Starlette recent")


def pytest_unconfigure(config):
    shutil.rmtree(DATA_ROOT, ignore_errors=True)


def pytest_collection_modifyitems(config, items):
    import fastapi

    if tuple(int(part) for part in fastapi.__version__.split(".")[:2]) >= (0, 100):
        return
    skip = pytest.mark.skip(reason="client de test de Starlette trop ancien (profil Android)")
    for item in items:
        if "recent_stack" in item.keywords:
            item.add_marker(skip)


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
