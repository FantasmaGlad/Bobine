import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import settings
from app.database import SessionLocal
from app.imports.media.video import import_video
from app.media.probe import probe
from app.media.sidecar import media_native
from app.models import ImportSource, Video
from app.storage import indexer

pytestmark = pytest.mark.usefixtures("own_database")


@pytest.fixture()
def rejecting_probe(monkeypatch):
    def refuse(cmd, timeout, check):
        raise subprocess.CalledProcessError(1, cmd, stderr=f"{cmd[-1]}: Invalid data found when processing input")

    monkeypatch.setattr(media_native, "is_enabled", lambda: False)
    monkeypatch.setattr(probe, "run_ffprobe", refuse)


@pytest.fixture()
def text_named_mp4(tmp_path):
    path = tmp_path / "notes.mp4"
    path.write_text("not a video")
    return path


def _videos() -> int:
    with SessionLocal() as db:
        return db.query(Video).count()


def test_a_file_the_probe_rejects_is_not_imported(rejecting_probe, text_named_mp4, tmp_path, monkeypatch):
    media_dir = tmp_path / "media"
    monkeypatch.setattr(settings, "media_dir", str(media_dir))
    before = _videos()

    with pytest.raises(ValueError) as refused:
        import_video(str(text_named_mp4), "notes.mp4", ImportSource.upload)

    assert str(refused.value) == "Le fichier notes.mp4 n'est pas un média lisible."
    assert _videos() == before
    assert not media_dir.exists() or list(media_dir.iterdir()) == []


def test_a_library_file_the_probe_rejects_is_skipped_as_unreadable(rejecting_probe, text_named_mp4):
    unit = SimpleNamespace(files=[SimpleNamespace(absolute=str(text_named_mp4), rel="notes.mp4")])
    with SessionLocal() as db:
        assert indexer._index_video(db, 1, str(Path(text_named_mp4).parent), unit) == {"reason": "unreadable"}
