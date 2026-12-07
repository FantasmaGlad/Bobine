import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import SessionLocal, engine, init_db
from app.main import app
from app.models import ImportSource, Video

TITLES = ("Abdos pump", "Zumba pump pump pump", "Échauffement doux")


def _videos():
    init_db()
    with SessionLocal() as db:
        rows = [Video(file_path=f"data/test_videos/index_{n}.mp4", title=title, duration_seconds=60.0, source=ImportSource.upload)
                for n, title in enumerate(TITLES)]
        db.add_all(rows)
        db.commit()
        return [row.id for row in rows]


def _drop(ids):
    with SessionLocal() as db:
        db.query(Video).filter(Video.id.in_(ids)).delete(synchronize_session=False)
        db.commit()


def _found(**params):
    page = TestClient(app).get("/api/media", params={"kind": "video", **params}).json()
    return [entry["id"] for entry in page["items"]], page["total"]


def test_every_catalog_table_has_its_full_text_index():
    init_db()
    with engine.connect() as connection:
        names = {row[0] for row in connection.execute(text("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE '%\\_search' ESCAPE '\\'"))}
    assert names >= {"videos_search", "playlists_search", "audio_courses_search", "audio_playlists_search",
                     "backgrounds_search", "radio_tracks_search", "radio_playlists_search"}


def test_more_relevant_titles_come_first_and_the_alphabet_breaks_ties():
    abdos, zumba, _ = ids = _videos()
    try:
        found, total = _found(q="pump")
        assert [i for i in found if i in ids] == [zumba, abdos]
        assert total >= 2
    finally:
        _drop(ids)


def test_inner_fragments_accents_short_words_and_identifiers_still_match():
    abdos, _, warmup = ids = _videos()
    try:
        assert warmup in _found(q="CHAUFF")[0]
        assert warmup in _found(q="echauffement do")[0]
        assert _found(q=f"abdos {abdos}")[0] == [abdos]
    finally:
        _drop(ids)


def test_bulk_deletes_and_renames_outside_the_session_reach_the_index():
    abdos, zumba, warmup = ids = _videos()
    try:
        with SessionLocal() as db:
            db.query(Video).filter(Video.id == zumba).delete(synchronize_session=False)
            db.get(Video, abdos).title = "Gainage"
            db.commit()
        assert zumba not in _found(q="zumba")[0]
        assert abdos not in _found(q="abdos")[0]
        assert abdos in _found(q="gainage")[0]
    finally:
        _drop(ids)
