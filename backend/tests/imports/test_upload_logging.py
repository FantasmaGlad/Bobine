import logging
import os

import pytest
from fastapi.testclient import TestClient

from app.imports.staging import cleanup, receive, store

DATA = bytes(range(256)) * 100
SECRET_NAME = "Cours-Secret-Dupont.mov"
SECRET_FINGERPRINT = "Cours-Secret-Dupont.mov|25600|1700000000000"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "staging_dir", lambda: tmp_path)
    from app.main import app

    return TestClient(app)


def _messages(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "app.api.routes.uploads" or r.name.startswith("app.imports.staging.")]


def test_upload_lifecycle_is_logged_without_sensitive_data(client, caplog):
    caplog.set_level(logging.INFO)
    r = client.post("/api/uploads", json={"filename": SECRET_NAME, "size": len(DATA), "fingerprint": SECRET_FINGERPRINT})
    up = r.json()
    uid = up["upload_id"]
    half = len(DATA) // 2
    client.patch(f"/api/uploads/{uid}", content=DATA[:half], headers={"Upload-Offset": "0"})
    client.patch(f"/api/uploads/{uid}", content=DATA[half:], headers={"Upload-Offset": "999"})
    client.patch(f"/api/uploads/{uid}", content=DATA[half:], headers={"Upload-Offset": str(half)})
    client.post("/api/uploads", json={"filename": SECRET_NAME, "size": len(DATA), "fingerprint": SECRET_FINGERPRINT})
    receive.take_staged_upload(uid)

    text = "\n".join(_messages(caplog))
    assert f"Upload {uid[:8]} created: {len(DATA)} bytes, extension .mov" in text
    assert "chunk received" in text and f"{half} bytes in" in text
    assert "resume out of sync (client at 999, server at" in text
    assert "transfer complete" in text
    assert f"Upload {uid[:8]} handed to the import" in text
    assert "Secret" not in text and "Dupont" not in text and "1700000000000" not in text
    assert uid not in text


def test_resumed_session_and_abort_are_logged(client, caplog):
    caplog.set_level(logging.INFO)
    up = client.post("/api/uploads", json={"filename": "a.mp4", "size": len(DATA), "fingerprint": "fp"}).json()
    client.patch(f"/api/uploads/{up['upload_id']}", content=DATA[:1000], headers={"Upload-Offset": "0"})
    again = client.post("/api/uploads", json={"filename": "a.mp4", "size": len(DATA), "fingerprint": "fp"}).json()
    assert again["upload_id"] == up["upload_id"]
    client.delete(f"/api/uploads/{up['upload_id']}")
    text = "\n".join(_messages(caplog))
    assert "resumed: 1000/25600 bytes already received" in text
    assert "abandoned by the client (1000 bytes received" in text


def test_unknown_session_and_incomplete_take_are_logged(client, caplog):
    caplog.set_level(logging.INFO)
    assert client.get("/api/uploads/" + "0" * 32).status_code == 404
    up = client.post("/api/uploads", json={"filename": "a.mp4", "size": 100, "fingerprint": None}).json()
    with pytest.raises(Exception):
        receive.take_staged_upload(up["upload_id"])
    text = "\n".join(_messages(caplog))
    assert "session not found or expired" in text
    assert "transfer is incomplete (0/100 bytes)" in text


def test_invalid_id_is_never_echoed_in_logs(client, caplog):
    caplog.set_level(logging.INFO)
    client.get("/api/uploads/" + "x" * 32)
    assert "xxxx" not in "\n".join(_messages(caplog))


def test_disk_full_refusal_and_purge_are_logged(client, caplog, monkeypatch, tmp_path):
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(store, "free_bytes", lambda: 10 * 1_048_576)
    r = client.post("/api/uploads", json={"filename": "gros.mov", "size": 50 * 1_048_576, "fingerprint": None})
    assert r.status_code == 507
    old = tmp_path / ("e" * 32 + ".part")
    old.write_bytes(b"x")
    os.utime(old, (1, 1))
    assert cleanup.purge_stale() == 1
    text = "\n".join(_messages(caplog))
    assert "not enough disk space (10 MB free" in text and "50 MB announced" in text
    assert "Stale uploads purged: 1 file(s)" in text
