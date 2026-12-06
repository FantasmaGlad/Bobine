import io
import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")
os.environ.setdefault("BOBINE_MEDIA_DIR", "data/test_videos")
os.environ.setdefault("BOBINE_WATCH_DIR", "data/test_watched")
os.environ.setdefault("BOBINE_THUMBNAILS_DIR", "data/test_thumbnails")

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.bounded_copy import copy_bounded
from app.api.contract import MEBIBYTE
from app.api.routes import radio_announcements


def test_an_upload_at_the_limit_is_copied_whole():
    target = io.BytesIO()
    assert copy_bounded(io.BytesIO(b"x" * 10), target, 10) == 10
    assert target.getvalue() == b"x" * 10


def test_an_upload_spanning_several_reads_is_copied_whole():
    data = bytes(range(256)) * (MEBIBYTE // 128)
    target = io.BytesIO()
    assert copy_bounded(io.BytesIO(data), target, 3 * MEBIBYTE) == len(data)
    assert target.getvalue() == data


def test_an_upload_over_the_limit_is_refused_without_reading_the_rest():
    source = io.BytesIO(b"x" * (4 * MEBIBYTE))
    target = io.BytesIO()
    with pytest.raises(HTTPException) as refused:
        copy_bounded(source, target, 2 * MEBIBYTE)
    assert refused.value.status_code == 413
    assert refused.value.detail == "Fichier trop volumineux (2 Mo maximum)."
    assert source.tell() == 2 * MEBIBYTE + 1
    assert len(target.getvalue()) <= 2 * MEBIBYTE


def test_an_announcement_over_the_limit_is_refused_before_import(monkeypatch):
    from app.main import app

    imported = []
    monkeypatch.setattr(radio_announcements, "AUDIO_UPLOAD_MAX_BYTES", MEBIBYTE)
    monkeypatch.setattr(radio_announcements, "import_radio_announcement", lambda *args: imported.append(args))
    response = TestClient(app).post(
        "/api/radio/announcements/upload",
        files={"file": ("rappel.mp3", b"x" * (MEBIBYTE + 1), "audio/mpeg")},
        data={"description": "Fermeture"},
    )
    assert response.status_code == 413
    assert response.json()["detail"] == {"code": "too_large", "message": "Fichier trop volumineux (1 Mo maximum)."}
    assert imported == []
