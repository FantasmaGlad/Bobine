import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

from fastapi.testclient import TestClient

from app.api.contract import MEBIBYTE
from app.api.routes.settings import values
from app.main import app


def test_a_logo_over_the_limit_is_refused_before_decoding(monkeypatch):
    written = []
    monkeypatch.setattr(values, "IMAGE_UPLOAD_MAX_BYTES", MEBIBYTE)
    monkeypatch.setattr(values, "_write_logo", written.append)
    response = TestClient(app).post(
        "/api/settings/logo",
        files={"file": ("logo.png", b"x" * (MEBIBYTE + 1), "image/png")},
    )
    assert response.status_code == 413
    assert response.json()["detail"] == {"code": "too_large", "message": "Fichier trop volumineux (1 Mo maximum)."}
    assert written == []
