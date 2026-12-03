import os

os.environ["BOBINE_DATABASE_URL"] = "sqlite:///data/test_database.db"
os.environ["BOBINE_MEDIA_DIR"] = "data/test_videos"
os.environ["BOBINE_WATCH_DIR"] = "data/test_watched"
os.environ["BOBINE_THUMBNAILS_DIR"] = "data/test_thumbnails"

import pytest

from app.utils.importer.naming import MediaName, parse_media_name

CASES = [
    ("rpm_40_final.mp4", [], MediaName("Rpm 40", "Rpm", "40")),
    ("rpm_40_final.mp4", ["RPM"], MediaName("RPM 40", "RPM", "40")),
    ("The Trip 40.mkv", ["The Trip"], MediaName("Trip 40", "Trip", "40")),
    ("Sprint-12 1080p.mp4", [], MediaName("Sprint 12", "Sprint", "12")),
    ("Body 1080 Sprint 7.mp4", [], MediaName("Sprint 7", "Sprint", "7")),
    ("Body 1080.mp4", ["body"], MediaName("body 1080", "body", "1080")),
    ("cours 2024.mp4", [], MediaName("cours 2024", "", "")),
    ("bodycombat.tar.gz", ["BodyCombat"], MediaName("bodycombat", "BodyCombat", "")),
    ("Été 3.m4a", [], MediaName("Été 3", "Été", "3")),
    ("x", ["", "y"], MediaName("x", "", "")),
]


@pytest.mark.parametrize(("raw", "known", "expected"), CASES)
def test_proposed_name_follows_the_interface_rule(raw, known, expected):
    assert parse_media_name(raw, known) == expected


def test_a_program_already_in_the_library_keeps_its_spelling():
    from app.catalog.programs import audio_programs
    from app.database import SessionLocal, init_db
    from app.models import AudioCourse

    init_db()
    with SessionLocal() as db:
        course = AudioCourse(title="Fixture RPM", program="RPM")
        db.add(course)
        db.commit()
        try:
            assert parse_media_name("rpm_41", audio_programs(db)).program == "RPM"
        finally:
            db.delete(course)
            db.commit()


def test_the_upload_screen_gets_the_same_names_from_the_server():
    from fastapi.testclient import TestClient

    from app.database import init_db
    from app.main import app

    init_db()
    client = TestClient(app)
    answer = client.post("/api/media/names", json={"kind": "audio", "names": ["Été 3.m4a", "cours 2024"]})
    assert answer.status_code == 200
    assert answer.json() == [{"title": "Été 3", "program": "Été", "release": "3"}, {"title": "cours 2024", "program": "", "release": ""}]


@pytest.mark.parametrize("body", [
    {"kind": "radio", "names": ["a"]},
    {"kind": "video", "names": ["a"] * 201},
    {"kind": "video", "names": ["a" * 513]},
])
def test_names_request_is_bounded(body):
    from fastapi.testclient import TestClient

    from app.main import app

    answer = TestClient(app).post("/api/media/names", json=body)
    assert answer.status_code == 422 and answer.json()["detail"]["code"] == "invalid"
