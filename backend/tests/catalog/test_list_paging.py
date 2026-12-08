import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal, init_db
from app.main import app
from app.models import Playlist

LISTS = ("/api/videos", "/api/playlists", "/api/schedule", "/api/backgrounds", "/api/audio", "/api/audio/tracks",
         "/api/audio-playlists", "/api/radio/tracks", "/api/radio/playlists", "/api/radio/announcements",
         "/api/radio/announcement-rules", "/api/import-jobs")


@pytest.fixture(autouse=True)
def _schema():
    init_db()


def _playlists(count):
    with SessionLocal() as db:
        rows = [Playlist(name=f"Pagination {n:02d}") for n in range(count)]
        db.add_all(rows)
        db.commit()
        return [row.id for row in rows]


def test_lists_are_whole_without_window():
    client = TestClient(app)
    for path in LISTS:
        answer = client.get(path)
        assert answer.status_code == 200 and isinstance(answer.json(), list), path
        assert "x-total-count" not in answer.headers, path


def test_window_pages_and_counts():
    ids = _playlists(5)
    try:
        client = TestClient(app)
        whole = [p["id"] for p in client.get("/api/playlists").json()]
        answer = client.get("/api/playlists", params={"limit": 2, "offset": 1})
        assert [p["id"] for p in answer.json()] == whole[1:3]
        assert answer.headers["x-total-count"] == str(len(whole))
        assert client.get("/api/playlists", params={"limit": 0}).status_code == 422
        assert client.get("/api/playlists", params={"limit": 2, "offset": 10**30}).status_code == 422
        assert client.get("/api/metrics/ratings", params={"limit": -1}).status_code == 422
    finally:
        with SessionLocal() as db:
            db.query(Playlist).filter(Playlist.id.in_(ids)).delete()
            db.commit()


def test_every_list_accepts_a_window():
    client = TestClient(app)
    for path in LISTS:
        answer = client.get(path, params={"limit": 1})
        assert answer.status_code == 200 and len(answer.json()) <= 1, path
        assert answer.headers["x-total-count"].isdigit(), path


def test_activity_log_keeps_its_default_page_and_reports_the_total():
    from app.models import ActivityLog

    init_db()
    with SessionLocal() as db:
        rows = [ActivityLog(event_type="test_paging", detail=str(n)) for n in range(3)]
        db.add_all(rows)
        db.commit()
        ids = [row.id for row in rows]
    try:
        client = TestClient(app)
        answer = client.get("/api/logs/activity", params={"event_type": "test_paging", "limit": 2})
        assert [entry["detail"] for entry in answer.json()] == ["2", "1"]
        assert answer.headers["x-total-count"] == "3"
        assert client.get("/api/logs/activity", params={"event_type": "test_paging"}).headers["x-total-count"] == "3"
    finally:
        with SessionLocal() as db:
            db.query(ActivityLog).filter(ActivityLog.id.in_(ids)).delete(synchronize_session=False)
            db.commit()


def test_activity_log_purge_refuses_a_count_no_table_can_hold():
    client = TestClient(app, raise_server_exceptions=False)
    answer = client.delete("/api/logs/activity", params={"limit": 99999999999999999999})
    assert answer.status_code == 422
    assert answer.json()["detail"]["code"] == "invalid"
