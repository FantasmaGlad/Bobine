import os

os.environ["BOBINE_DATABASE_URL"] = "sqlite:///data/test_database.db"
os.environ["BOBINE_MEDIA_DIR"] = "data/test_videos"
os.environ["BOBINE_WATCH_DIR"] = "data/test_watched"
os.environ["BOBINE_THUMBNAILS_DIR"] = "data/test_thumbnails"

import json

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import RadioPlaylist, Schedule, ScheduleOverride, ScheduleTargetType, ScheduleType
from app.scheduling.windows import RadioWindow, radio_window


def _clean_db():
    with SessionLocal() as db:
        db.query(ScheduleOverride).delete()
        db.query(Schedule).delete()
        db.query(RadioPlaylist).filter(RadioPlaylist.name == "Fenêtres").delete()
        db.commit()


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr("app.api.routes.schedule.schedules.sync_schedule_job", lambda schedule: None)
    with TestClient(app) as c:
        _clean_db()
        yield c
        _clean_db()


@pytest.fixture()
def playlist_id():
    with SessionLocal() as db:
        playlist = RadioPlaylist(name="Fenêtres")
        db.add(playlist)
        db.commit()
        return playlist.id


def _window(playlist_id, days, start, end, channel="cable", **extra):
    return {"target_type": "radio_playlist", "target_id": playlist_id, "channel": channel, "schedule_type": "recurring",
            "days_of_week": days, "time_of_day": start, "end_time": end, **extra}


def test_windows_overlap_only_on_a_shared_day_and_a_shared_minute():
    morning = RadioWindow(frozenset({0, 2}), "08:00", "10:00")
    assert morning.overlaps(RadioWindow(frozenset({2}), "09:59", "11:00"))
    assert morning.overlaps(RadioWindow(frozenset({0}), "07:00", "12:00"))
    assert not morning.overlaps(RadioWindow(frozenset({2}), "10:00", "11:00"))
    assert not morning.overlaps(RadioWindow(frozenset({1}), "08:00", "10:00"))


def test_only_active_bounded_radio_windows_occupy_time():
    rule = json.dumps({"days_of_week": [0], "time": "08:00", "end_time": "10:00"})
    radio, recurring = ScheduleTargetType.radio_playlist, ScheduleType.recurring
    assert radio_window(radio, recurring, True, rule) == RadioWindow(frozenset({0}), "08:00", "10:00")
    assert radio_window(radio, recurring, False, rule) is None
    assert radio_window(ScheduleTargetType.playlist, recurring, True, rule) is None
    assert radio_window(radio, ScheduleType.once, True, None) is None
    assert radio_window(radio, recurring, True, json.dumps({"days_of_week": [0], "time": "08:00"})) is None
    assert radio_window(radio, recurring, True, json.dumps({"days_of_week": [0], "time": "08:00", "mode": "24_7"})) is None
    assert radio_window(radio, recurring, True, "{") is None


def test_an_overlapping_radio_window_of_the_same_output_is_refused(client, playlist_id):
    first = client.post("/api/schedule", json=_window(playlist_id, [0, 2], "08:00", "10:00"))
    assert first.status_code == 200, first.text
    refused = client.post("/api/schedule", json=_window(playlist_id, [2], "09:30", "11:00"))
    assert refused.status_code == 409
    detail = refused.json()["detail"]
    assert detail["code"] == "schedule_overlap"
    assert detail["schedule_id"] == first.json()["id"]
    assert "08:00 à 10:00" in detail["message"]


def test_touching_windows_other_days_other_outputs_and_inactive_windows_are_accepted(client, playlist_id):
    assert client.post("/api/schedule", json=_window(playlist_id, [0], "08:00", "10:00")).status_code == 200
    for payload in (
        _window(playlist_id, [0], "10:00", "12:00"),
        _window(playlist_id, [1], "08:00", "10:00"),
        _window(playlist_id, [0], "08:00", "10:00", channel="network"),
        _window(playlist_id, [0], "09:00", "11:00", active=False),
        _window(playlist_id, [0], "09:00", None, is_24_7=True),
    ):
        response = client.post("/api/schedule", json=payload)
        assert response.status_code == 200, (payload, response.text)


def test_a_window_moved_over_another_is_refused_but_may_change_in_place(client, playlist_id):
    client.post("/api/schedule", json=_window(playlist_id, [0], "08:00", "10:00"))
    later = client.post("/api/schedule", json=_window(playlist_id, [0], "12:00", "14:00")).json()
    assert client.put(f"/api/schedule/{later['id']}", json=_window(playlist_id, [0], "11:00", "14:00")).status_code == 200
    assert client.put(f"/api/schedule/{later['id']}", json=_window(playlist_id, [0], "09:00", "14:00")).status_code == 409
    with SessionLocal() as db:
        stored = json.loads(db.get(Schedule, later["id"]).recurrence_rule)
    assert stored["time"] == "11:00"
