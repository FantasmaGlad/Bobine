import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

from fastapi.testclient import TestClient

from app.api import contract
from app.catalog.entries import LOADERS
from sqlalchemy import event

from app.catalog.search import catalog
from app.database import SessionLocal, engine, init_db
from app.main import app
from app.models import ImportSource, Playlist, PlaylistItem, Video


def _seed():
    init_db()
    with SessionLocal() as db:
        video = Video(file_path="data/test_videos/catalog_a.mp4", title="Échauffement Énergie", duration_seconds=600.0,
                      source=ImportSource.upload, program="BODYPUMP")
        db.add(video)
        db.flush()
        playlist = Playlist(name="Catalogue du soir")
        db.add(playlist)
        db.flush()
        db.add(PlaylistItem(playlist_id=playlist.id, video_id=video.id, position=0))
        db.commit()
        return video.id, playlist.id


def _cleanup(video_id, playlist_id):
    with SessionLocal() as db:
        db.query(PlaylistItem).filter(PlaylistItem.playlist_id == playlist_id).delete()
        db.query(Playlist).filter(Playlist.id == playlist_id).delete()
        db.query(Video).filter(Video.id == video_id).delete()
        db.commit()


def test_every_media_kind_has_a_loader():
    assert tuple(LOADERS) == contract.MEDIA_KINDS
    assert set(contract.PLAYABLE_MEDIA) <= set(contract.MEDIA_KINDS)


def test_catalog_lists_searches_and_pages():
    video_id, playlist_id = _seed()
    try:
        client = TestClient(app)
        found = client.get("/api/media", params={"q": "echauffement energie"}).json()
        assert [(e["kind"], e["id"]) for e in found["items"]] == [("video", video_id)]
        assert found["items"][0]["subtitle"] == "BODYPUMP"
        playlists = client.get("/api/media", params={"kind": "playlist", "q": "catalogue"}).json()["items"]
        assert playlists[0]["id"] == playlist_id and playlists[0]["duration_seconds"] == 600.0
        page = client.get("/api/media", params={"limit": 1, "offset": 0}).json()
        assert len(page["items"]) == 1 and page["total"] >= 2 and page["limit"] == 1
    finally:
        _cleanup(video_id, playlist_id)


def test_the_total_is_read_from_the_counts_per_kind():
    video_id, playlist_id = _seed()
    counting = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if "count(" in statement.lower():
            counting.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        with SessionLocal() as db:
            everything = catalog(db, None, "catalogue", 100, 0)
            assert everything["total"] == sum(everything["kinds"].values()) == len(everything["items"])
            playlists = catalog(db, "playlist", "catalogue", 100, 0)
            assert playlists["total"] == playlists["kinds"]["playlist"] == len(playlists["items"])
            assert playlists["kinds"] == everything["kinds"]
        assert len(counting) == 2
    finally:
        event.remove(engine, "before_cursor_execute", record)
        _cleanup(video_id, playlist_id)


def test_searches_of_one_shape_share_a_statement_and_keep_their_own_words():
    from app.catalog import query

    video_id, playlist_id = _seed()
    try:
        first, second = query.page(contract.MEDIA_KINDS, "echauffement e", 100, 0), query.page(contract.MEDIA_KINDS, "catalogue d", 100, 0)
        assert first[0] is second[0] and first[1] != second[1]
        assert query.counts("echauffement")[0] is query.counts("catalogue")[0]
        with SessionLocal() as db:
            assert [(e["kind"], e["id"]) for e in catalog(db, None, "echauffement e", 100, 0)["items"]] == [("video", video_id)]
            assert [(e["kind"], e["id"]) for e in catalog(db, None, "catalogue d", 100, 0)["items"]] == [("playlist", playlist_id)]
            assert catalog(db, None, "echauffement e", 100, 0)["kinds"]["video"] == 1
    finally:
        _cleanup(video_id, playlist_id)


def test_unknown_kind_is_invalid():
    answer = TestClient(app).get("/api/media", params={"kind": "cassette"})
    assert answer.status_code == 422 and answer.json()["detail"]["code"] == "invalid"


def test_pages_follow_one_another_in_order():
    video_id, playlist_id = _seed()
    try:
        client = TestClient(app)
        full = client.get("/api/media", params={"limit": 1000}).json()
        keys = [(e["kind"], e["id"]) for e in full["items"]]
        assert full["total"] == len(keys) and len(set(keys)) == len(keys)
        second = client.get("/api/media", params={"limit": 1, "offset": 1}).json()["items"]
        assert [(e["kind"], e["id"]) for e in second] == keys[1:2]
        assert client.get("/api/media", params={"q": "introuvable zzz"}).json() == {"items": [], "total": 0, "kinds": dict.fromkeys(contract.MEDIA_KINDS, 0),
                                                                                   "limit": 100, "offset": 0}
    finally:
        _cleanup(video_id, playlist_id)


def test_a_rename_is_found_at_once_under_its_new_name():
    video_id, playlist_id = _seed()
    try:
        with SessionLocal() as db:
            video = db.get(Video, video_id)
            video.title, video.program = "Récupération Douce", "BODYBALANCE"
            db.commit()
            assert (video.search_key, video.sort_key) == ("recuperation douce bodybalance", "recuperation douce")
        client = TestClient(app)
        assert [e["id"] for e in client.get("/api/media", params={"kind": "video", "q": "recuperation bodybalance"}).json()["items"]] == [video_id]
        assert client.get("/api/media", params={"kind": "video", "q": "echauffement"}).json()["total"] == 0
    finally:
        _cleanup(video_id, playlist_id)


def test_existing_rows_receive_their_keys_at_startup():
    from sqlalchemy import update

    from app.database import migrations

    video_id, playlist_id = _seed()
    try:
        with SessionLocal() as db:
            db.execute(update(Video).where(Video.id == video_id).values(search_key=None, sort_key=None))
            db.commit()
        migrations.migrate_backfill_catalog_keys()
        with SessionLocal() as db:
            video = db.get(Video, video_id)
            assert (video.search_key, video.sort_key) == ("echauffement energie bodypump", "echauffement energie")
    finally:
        _cleanup(video_id, playlist_id)
