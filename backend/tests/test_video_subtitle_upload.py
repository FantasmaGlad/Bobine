import os
import tempfile

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

from fastapi.testclient import TestClient

from app.api.routes.videos import uploads
from app.main import app
from app.media.subtitles import MAX_SUBTITLE_BYTES


def test_a_joined_subtitle_over_the_limit_refuses_the_upload_and_leaves_no_file(tmp_path, monkeypatch):
    received = []
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(uploads, "receive_single_upload", lambda *args: received.append(args))
    response = TestClient(app).post(
        "/api/videos/upload",
        files=[
            ("file", ("cours.mp4", b"video", "video/mp4")),
            ("subtitles", ("cours.fr.srt", b"1\n", "application/x-subrip")),
            ("subtitles", ("cours.en.srt", b"x" * (MAX_SUBTITLE_BYTES + 1), "application/x-subrip")),
        ],
    )
    assert response.status_code == 413
    assert response.json()["detail"] == {"code": "too_large", "message": "Fichier trop volumineux (2 Mo maximum)."}
    assert received == []
    assert list(tmp_path.iterdir()) == []


def test_a_failed_video_reception_removes_the_staged_subtitles(tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    response = TestClient(app).post(
        "/api/videos/upload",
        files=[("subtitles", ("cours.fr.srt", b"1\n", "application/x-subrip"))],
    )
    assert response.status_code == 422
    assert list(tmp_path.iterdir()) == []
