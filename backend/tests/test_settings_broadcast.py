import os

os.environ["BOBINE_DATABASE_URL"] = "sqlite:///data/test_database.db"
os.environ["BOBINE_MEDIA_DIR"] = "data/test_videos"
os.environ["BOBINE_WATCH_DIR"] = "data/test_watched"
os.environ["BOBINE_THUMBNAILS_DIR"] = "data/test_thumbnails"

from fastapi.testclient import TestClient

from app.database import init_db
from app.main import app


def test_changing_the_wait_between_courses_reaches_every_open_page(monkeypatch):
    sent = []

    async def capture(message):
        sent.append(message)

    monkeypatch.setattr("app.settings.values.ws_manager.broadcast", capture)
    init_db()
    client = TestClient(app)
    previous = client.get("/api/settings").json()["wait_time_between_courses"]
    target = 7 if previous != 7 else 8
    try:
        assert client.put("/api/settings", json={"wait_time_between_courses": target}).status_code == 200
        changes = [m for m in sent if m.get("event") == "settings_change"]
        assert changes and changes[-1]["wait_time_between_courses"] == target
    finally:
        client.put("/api/settings", json={"wait_time_between_courses": previous})
