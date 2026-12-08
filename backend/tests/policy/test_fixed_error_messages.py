import io
import os
import zipfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.routes import radio_announcements
from app.api.routes.radio import tracks
from app.api.routes.settings import backup, maintenance
from app.api.routes.videos import library
from app.config import settings
from app.database import SessionLocal, init_db
from app.main import app
from app.models import ImportSource, RadioTrack
from app.imports.staged_uploads import receive_multiple_uploads, receive_single_upload

SECRET = "/srv/private/bobine.db"


def _fails(*args, **kwargs):
    raise OSError(13, "Permission denied", SECRET)


def _message(response):
    return response.json()["detail"]["message"]


class _Unreadable:
    def read(self, size=-1):
        _fails()


def test_a_failed_single_reception_does_not_repeat_the_exception():
    with pytest.raises(HTTPException) as refused:
        receive_single_upload(SimpleNamespace(filename="cours.mp4", file=_Unreadable()), None)
    assert (refused.value.status_code, refused.value.detail) == (422, "Réception du fichier impossible.")


def test_a_failed_multiple_reception_does_not_repeat_the_exception():
    with pytest.raises(HTTPException) as refused:
        receive_multiple_uploads([SimpleNamespace(filename="a.mp3", file=_Unreadable())], "test_fixed_", 1024)
    assert (refused.value.status_code, refused.value.detail) == (422, "Réception du fichier impossible.")


def test_a_failed_announcement_import_does_not_repeat_the_exception(monkeypatch):
    monkeypatch.setattr(radio_announcements, "import_radio_announcement", _fails)
    response = TestClient(app).post(
        "/api/radio/announcements/upload", files={"file": ("rappel.mp3", b"x", "audio/mpeg")}, data={"description": "Fermeture"},
    )
    assert (response.status_code, _message(response)) == (422, "Import impossible.")


@pytest.fixture()
def track_id():
    init_db()
    with SessionLocal() as db:
        track = RadioTrack(file_path="/nowhere/fixed-message.mp3", title="Piste", source=ImportSource.upload)
        db.add(track)
        db.commit()
        identifier = track.id
    yield identifier
    with SessionLocal() as db:
        db.query(RadioTrack).filter(RadioTrack.id == identifier).delete()
        db.commit()


def test_a_refused_cover_does_not_repeat_the_exception(track_id, monkeypatch):
    monkeypatch.setattr(tracks, "save_cover_image", _fails)
    response = TestClient(app).post(f"/api/radio/tracks/{track_id}/cover", files={"file": ("pochette.png", b"x", "image/png")})
    assert (response.status_code, _message(response)) == (422, "Image invalide.")


def test_an_unreadable_backup_database_does_not_repeat_the_exception(tmp_path):
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("database.db", b"SQLite format 3\x00" + b"x" * 200)
    archive.seek(0)
    with pytest.raises(HTTPException) as refused:
        backup._stage_backup_archive(archive, tmp_path)
    assert (refused.value.status_code, refused.value.detail) == (422, "Échec de validation de la base de données.")


def test_an_unreadable_disk_does_not_repeat_the_exception(monkeypatch):
    monkeypatch.setattr(maintenance.shutil, "disk_usage", _fails)
    response = TestClient(app).get("/api/settings/storage")
    assert (response.status_code, _message(response)) == (500, "Impossible de lire l'espace disque.")


def test_a_folder_that_cannot_be_opened_does_not_repeat_the_exception(monkeypatch):
    Path(settings.media_dir).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("app.host.registry.is_android", lambda: False)
    monkeypatch.setattr(maintenance.host, "open_folder", _fails)
    response = TestClient(app).post("/api/settings/open-path", json={"path": str(settings.media_dir)})
    assert (response.status_code, _message(response)) == (500, "Impossible d'ouvrir le gestionnaire de fichiers.")


def test_a_video_that_cannot_be_probed_does_not_repeat_the_exception(monkeypatch):
    monkeypatch.setattr(library, "video_or_404", lambda db, video_id: SimpleNamespace(storage_id=None, file_path="cours.mp4"))
    monkeypatch.setattr(library, "extract_metadata", _fails)
    response = TestClient(app).post("/api/videos/1/normalize")
    assert (response.status_code, _message(response)) == (422, "Impossible d'analyser la vidéo.")
