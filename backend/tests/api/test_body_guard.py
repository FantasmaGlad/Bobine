import asyncio
import os
from collections import namedtuple

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api import body_guard
from app.api.body_guard import BoundedReceive, upload_routes
from app.api.contract import IN_MEMORY_BODY_MAX_BYTES
from app.api.routes.settings import values
from app.main import app
from app.imports import staged_uploads


def _refusal():
    return HTTPException(status_code=413, detail="trop")


def _channel(*bodies):
    pending = [{"type": "http.request", "body": body, "more_body": True} for body in bodies]
    reads = []

    async def receive():
        reads.append(1)
        return pending.pop(0)

    return receive, reads


def test_a_body_within_the_limit_is_passed_through():
    receive, _ = _channel(b"x" * 6, b"x" * 4)
    bounded = BoundedReceive(receive, 10, None, _refusal)
    assert asyncio.run(bounded())["body"] == b"x" * 6
    assert asyncio.run(bounded())["body"] == b"x" * 4


def test_a_body_that_grows_past_the_limit_is_refused():
    receive, _ = _channel(b"x" * 6, b"x" * 5)
    bounded = BoundedReceive(receive, 10, None, _refusal)
    asyncio.run(bounded())
    with pytest.raises(HTTPException):
        asyncio.run(bounded())


def test_a_declared_length_over_the_limit_is_refused_without_reading():
    receive, reads = _channel(b"x")
    with pytest.raises(HTTPException):
        asyncio.run(BoundedReceive(receive, 10, 11, _refusal)())
    assert reads == []


def test_only_routes_that_take_files_are_upload_routes():
    routes = upload_routes(app.openapi())

    def known(method, path):
        return any(verb == method and pattern.match(path) for verb, pattern in routes)

    assert known("POST", "/api/settings/logo") and known("POST", "/api/videos/upload") and known("POST", "/api/radio/tracks/7/cover")
    assert not known("POST", "/api/uploads") and not known("PATCH", "/api/uploads/abc") and not known("GET", "/api/settings/logo")


def test_a_resumable_chunk_fits_in_the_memory_limit():
    assert staged_uploads.CHUNK_SIZE <= IN_MEMORY_BODY_MAX_BYTES


@pytest.fixture()
def small_memory_limit(monkeypatch):
    monkeypatch.setattr(body_guard, "IN_MEMORY_BODY_MAX_BYTES", 1024)


def test_an_oversized_json_body_is_refused(small_memory_limit):
    response = TestClient(app).post("/api/uploads", json={"filename": "cours.mp4", "size": 1, "padding": "x" * 2048})
    assert response.status_code == 413
    assert response.json()["detail"] == {"code": "too_large", "message": "Requête trop volumineuse (0 Mo maximum)."}


def test_a_multipart_body_sent_to_a_json_route_keeps_the_memory_limit(small_memory_limit):
    response = TestClient(app).post("/api/uploads", files={"file": ("cours.mp4", b"x" * 2048, "video/mp4")})
    assert response.status_code == 413


def test_a_file_upload_is_not_held_to_the_memory_limit(small_memory_limit):
    response = TestClient(app).post("/api/settings/logo", files={"file": ("logo.png", b"x" * 4096, "image/png")})
    assert response.status_code == 422
    assert response.json()["detail"]["message"] == "Image illisible"


def test_a_file_upload_larger_than_the_free_space_is_refused_before_the_route(monkeypatch):
    usage = namedtuple("usage", "total used free")
    written = []
    monkeypatch.setattr(body_guard.shutil, "disk_usage", lambda path: usage(8192, 6144, 2048))
    monkeypatch.setattr(values, "_write_logo", written.append)
    response = TestClient(app).post("/api/settings/logo", files={"file": ("logo.png", b"x" * 4096, "image/png")})
    assert response.status_code == 507
    assert response.json()["detail"] == {"code": "insufficient_storage", "message": "Espace disque insuffisant sur le serveur."}
    assert written == []
