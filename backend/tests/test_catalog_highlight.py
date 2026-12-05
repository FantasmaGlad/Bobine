import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

from fastapi.testclient import TestClient

from app.catalog.fold import words
from app.catalog.highlight import segments
from app.database import SessionLocal, init_db
from app.main import app
from app.models import ImportSource, RadioTrack, Video


def _marked(text, query):
    return [(run["text"], run["match"]) for run in segments(text, words(query))]


def test_runs_keep_the_original_text_and_mark_folded_matches():
    assert _marked("Échauffement doux", "echauf DOUX") == [("Échauf", True), ("fement ", False), ("doux", True)]
    assert _marked("Straße", "strasse") == [("Straße", True)]
    assert _marked("e\u0301te\u0301", "ete") == [("e\u0301te\u0301", True)]
    assert _marked("\u00e9t\u00e9 doux", "ETE") == [("\u00e9t\u00e9", True), (" doux", False)]
    assert _marked("pump pump", "pu") == [("pu", True), ("mp ", False), ("pu", True), ("mp", False)]
    assert _marked("Abdos", "") == [("Abdos", False)]
    assert segments(None, ["x"]) == []


def _seed():
    init_db()
    with SessionLocal() as db:
        video = Video(file_path="data/test_videos/highlight.mp4", source=ImportSource.upload, title="Échauffement matinal", program="Pilates",
                      duration_seconds=60.0)
        track = RadioTrack(file_path="data/test_radio/highlight.mp3", source=ImportSource.upload, title="Matinale", artist="Zoé")
        db.add_all([video, track])
        db.commit()
        return video.id, track.id


def _drop(video_id, track_id):
    with SessionLocal() as db:
        db.query(Video).filter(Video.id == video_id).delete(synchronize_session=False)
        db.query(RadioTrack).filter(RadioTrack.id == track_id).delete(synchronize_session=False)
        db.commit()


def test_media_page_counts_every_kind_and_highlights_the_search():
    video_id, track_id = _seed()
    try:
        client = TestClient(app)
        page = client.get("/api/media", params={"kind": "video", "q": "matinal"}).json()
        assert set(page["kinds"]) == {"video", "playlist", "audio", "audio-playlist", "background", "radio-track", "radio-playlist"}
        assert page["kinds"]["video"] >= 1 and page["kinds"]["radio-track"] >= 1
        assert {item["kind"] for item in page["items"]} == {"video"}
        entry = next(item for item in page["items"] if item["id"] == video_id)
        assert entry["highlight"]["title"] == [{"text": "Échauffement ", "match": False}, {"text": "matinal", "match": True}]
        assert entry["highlight"]["subtitle"] == [{"text": "Pilates", "match": False}]
        plain = client.get("/api/media", params={"kind": "video"}).json()
        assert all(item["highlight"] is None for item in plain["items"])
        assert plain["kinds"]["video"] == plain["total"]
    finally:
        _drop(video_id, track_id)
