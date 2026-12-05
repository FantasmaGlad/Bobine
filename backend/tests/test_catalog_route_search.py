import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import SessionLocal, engine, init_db
from app.main import app
from app.models import ImportSource, RadioTrack, Video


def _seed():
    init_db()
    with SessionLocal() as db:
        track = RadioTrack(file_path="data/test_radio/route_search.mp3", source=ImportSource.upload, title="Écho lointain", artist="Zoé", album="Rêverie")
        video = Video(file_path="data/test_videos/route_search.mp4", source=ImportSource.upload, title="Échauffement matinal", program="Pilates",
                      duration_seconds=60.0)
        db.add_all([track, video])
        db.commit()
        return track.id, video.id


def _drop(track_id, video_id):
    with SessionLocal() as db:
        db.query(RadioTrack).filter(RadioTrack.id == track_id).delete(synchronize_session=False)
        db.query(Video).filter(Video.id == video_id).delete(synchronize_session=False)
        db.commit()


def _ids(path, **params):
    response = TestClient(app).get(path, params=params)
    assert response.status_code == 200, response.text
    return [row["id"] for row in response.json()]


def test_track_search_ignores_accents_and_covers_title_artist_and_album():
    track_id, video_id = _seed()
    try:
        for query in ("echo", "ZOE", "reverie", "lointain zoe"):
            assert track_id in _ids("/api/radio/tracks", q=query), query
        assert track_id not in _ids("/api/radio/tracks", q="echo absent")
    finally:
        _drop(track_id, video_id)


def test_video_search_ignores_accents_and_covers_title_and_program():
    track_id, video_id = _seed()
    try:
        for query in ("echauffement", "pilates", "matinal pil"):
            assert video_id in _ids("/api/videos", search=query), query
    finally:
        _drop(track_id, video_id)


def test_stored_track_keys_without_the_album_are_recomputed_at_startup():
    track_id, video_id = _seed()
    try:
        with engine.begin() as connection:
            connection.execute(text("UPDATE radio_tracks SET search_key = 'echo lointain zoe' WHERE id = :id"), {"id": track_id})
        init_db()
        assert track_id in _ids("/api/radio/tracks", q="reverie")
    finally:
        _drop(track_id, video_id)


def test_search_text_is_bounded_like_the_media_catalog():
    client = TestClient(app)
    assert client.get("/api/radio/tracks", params={"q": "x" * 201}).status_code == 422
    assert client.get("/api/videos", params={"search": "x" * 201}).status_code == 422
