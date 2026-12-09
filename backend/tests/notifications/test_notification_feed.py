from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal, init_db
from app.database.settings_store import put_setting
from app.events.activity_log import log_activity
from app.main import app
from app.models import ActivityLog
from app.notifications import feed
from app.notifications.catalog import CATALOG, IMPORT_EVENTS, get_notice
from app.settings import ui_language

ENABLED_BY_DEFAULT = [
    "schedule_not_launched", "output_lost", "update_failed", "update_installed", "port_fallback", "import_failed",
    "disk_space_low",
]
DISABLED_BY_DEFAULT = ["update_available", "import_finished", "schedule_launched"]


def _forget(session) -> None:
    session.query(ActivityLog).delete()
    for notice in CATALOG:
        put_setting(session, notice.setting, None)
    session.commit()


@pytest.fixture()
def db():
    init_db()
    with SessionLocal() as session:
        _forget(session)
        yield session
        _forget(session)


@pytest.fixture()
def english():
    ui_language.set_served("en")
    yield
    ui_language.set_served(ui_language.DEFAULT_LANGUAGE)


def test_the_catalog_holds_the_decided_events_with_their_default_state():
    assert [notice.id for notice in CATALOG if notice.enabled] == ENABLED_BY_DEFAULT
    assert [notice.id for notice in CATALOG if not notice.enabled] == DISABLED_BY_DEFAULT


def test_an_activity_type_belongs_to_one_event_only():
    events = [event for notice in CATALOG for event in notice.events]
    assert sorted(events) == sorted(set(events))


def test_the_feed_shows_the_enabled_events_oldest_first(db):
    log_activity(db, "import_failed", "cours.mp4")
    log_activity(db, "playlist_created", "Matin")
    log_activity(db, "schedule_launched", "Yoga")
    log_activity(db, "disk_space_low", "512 MiB")
    shown = feed.pending(db)
    assert [(item["event"], item["title"], item["detail"]) for item in shown["items"]] == [
        ("import_failed", "Import en échec", "cours.mp4"), ("disk_space_low", "Espace disque faible", "512 MiB"),
    ]
    assert shown["last_id"] == db.query(ActivityLog).count()


def test_an_event_disabled_by_default_is_shown_once_enabled(db):
    log_activity(db, "schedule_launched", "Yoga")
    feed.set_enabled(db, get_notice("schedule_launched"), True)
    assert [item["detail"] for item in feed.pending(db)["items"]] == ["Yoga"]


def test_an_event_enabled_by_default_is_hidden_once_disabled(db):
    log_activity(db, "import_failed", "cours.mp4")
    feed.set_enabled(db, get_notice("import_failed"), False)
    assert feed.pending(db)["items"] == []


@pytest.mark.parametrize("recorded", IMPORT_EVENTS)
def test_every_import_of_the_activity_log_is_a_finished_import(db, recorded):
    feed.set_enabled(db, get_notice("import_finished"), True)
    log_activity(db, recorded, "Cours")
    assert [(item["event"], item["title"]) for item in feed.pending(db)["items"]] == [("import_finished", "Import terminé")]


def test_the_feed_resumes_after_the_last_event_seen(db):
    for name in ("a.mp4", "b.mp4", "c.mp4"):
        log_activity(db, "import_failed", name)
    first = feed.pending(db)["items"][0]["id"]
    assert [item["detail"] for item in feed.pending(db, after=first)["items"]] == ["b.mp4", "c.mp4"]


def test_the_feed_leaves_out_what_happened_before_the_given_instant(db):
    db.add(ActivityLog(event_type="import_failed", detail="hier.mp4", timestamp=datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)))
    db.add(ActivityLog(event_type="import_failed", detail="ce matin.mp4", timestamp=datetime(2026, 12, 9, 8, 0, tzinfo=timezone.utc)))
    db.commit()
    since = datetime(2026, 12, 9, 0, 0, tzinfo=timezone.utc).timestamp()
    assert [item["detail"] for item in feed.pending(db, since=since)["items"]] == ["ce matin.mp4"]


def test_the_feed_serves_one_page_at_a_time(db):
    for index in range(feed.FEED_PAGE + 5):
        log_activity(db, "import_failed", f"{index}.mp4")
    page = feed.pending(db)["items"]
    assert [item["detail"] for item in page] == [f"{index}.mp4" for index in range(feed.FEED_PAGE)]
    rest = feed.pending(db, after=page[-1]["id"])["items"]
    assert [item["detail"] for item in rest] == [f"{index}.mp4" for index in range(feed.FEED_PAGE, feed.FEED_PAGE + 5)]


def test_titles_follow_the_language_served(db, english):
    log_activity(db, "import_failed", "cours.mp4")
    assert feed.pending(db)["items"][0]["title"] == "Import failed"
    assert feed.states(db)[0]["title"] == "Scheduled course not launched"


def test_the_route_lists_every_event_with_its_state(db):
    listed = TestClient(app).get("/api/notifications/events").json()
    assert [(entry["id"], entry["enabled"], entry["default"]) for entry in listed] == [
        (notice.id, notice.enabled, notice.enabled) for notice in CATALOG
    ]


def test_the_route_turns_an_event_on_and_off(db):
    client = TestClient(app)
    answer = client.put("/api/notifications/events/update_available", json={"enabled": True})
    assert (answer.status_code, answer.json()) == (200, {
        "id": "update_available", "title": "Mise à jour disponible", "enabled": True, "default": False,
    })
    assert client.put("/api/notifications/events/update_available", json={"enabled": False}).json()["enabled"] is False


def test_the_route_refuses_an_unknown_event(db):
    assert TestClient(app).put("/api/notifications/events/inconnu", json={"enabled": True}).status_code == 404


def test_the_route_serves_the_feed(db):
    log_activity(db, "output_lost", "Câblé")
    served = TestClient(app).get("/api/notifications", params={"after": 0, "since": 0}).json()
    assert [(item["event"], item["title"], item["detail"]) for item in served["items"]] == [
        ("output_lost", "Écran perdu pendant une lecture", "Câblé"),
    ]
    assert served["last_id"] == served["items"][0]["id"]


@pytest.mark.parametrize("params", [{"after": -1}, {"after": 2**63}, {"since": -1}, {"since": 1e12}, {"since": "hier"}])
def test_the_route_refuses_a_position_out_of_range(db, params):
    assert TestClient(app).get("/api/notifications", params=params).status_code == 422
