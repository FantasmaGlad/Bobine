import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

import pytest
from fastapi.testclient import TestClient

from app.api.contract import MEBIBYTE
from app.api.routes.radio import tracks
from app.database import SessionLocal, init_db
from app.main import app
from app.models import ImportSource, RadioTrack


@pytest.fixture()
def track_id():
    init_db()
    with SessionLocal() as db:
        track = RadioTrack(file_path="/nowhere/cover-limit.mp3", title="Piste", source=ImportSource.upload)
        db.add(track)
        db.commit()
        identifier = track.id
    yield identifier
    with SessionLocal() as db:
        db.query(RadioTrack).filter(RadioTrack.id == identifier).delete()
        db.commit()


def test_a_cover_over_the_limit_is_refused_before_decoding(track_id, monkeypatch):
    decoded = []
    monkeypatch.setattr(tracks, "IMAGE_UPLOAD_MAX_BYTES", MEBIBYTE)
    monkeypatch.setattr(tracks, "save_cover_image", lambda *args: decoded.append(args))
    response = TestClient(app).post(
        f"/api/radio/tracks/{track_id}/cover",
        files={"file": ("pochette.png", b"x" * (MEBIBYTE + 1), "image/png")},
    )
    assert response.status_code == 413
    assert response.json()["detail"] == {"code": "too_large", "message": "Fichier trop volumineux (1 Mo maximum)."}
    assert decoded == []
    with SessionLocal() as db:
        assert db.get(RadioTrack, track_id).cover_path is None
