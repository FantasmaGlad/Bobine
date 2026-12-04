import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")
os.environ.setdefault("BOBINE_MEDIA_DIR", "data/test_videos")

from app import database
from app.api.routes.radio.catalog import list_albums
from app.models import ImportSource, RadioTrack

PREFIX = "albumtest-"


def _track(n, album, *, album_artist=None, artist=None, year=None, disc=None, number=None, cover=False):
    return RadioTrack(
        file_path=f"{PREFIX}{n}.mp3", title=f"{PREFIX}{n}", album=album, album_artist=album_artist, artist=artist,
        year=year, disc_number=disc, track_number=number, cover_path=f"{PREFIX}{n}.jpg" if cover else None,
        duration_seconds=60.0, source=ImportSource.upload,
    )


def test_albums_group_tracks_and_keep_the_first_year_and_cover_in_disc_order():
    database.init_db()
    db = database.SessionLocal()
    try:
        tracks = [
            _track(1, f"{PREFIX}Live", album_artist="", artist=f"{PREFIX}Band", year=None, disc=2, number=1, cover=True),
            _track(2, f"{PREFIX}Live", artist=f"{PREFIX}Band", year=2001, disc=1, number=2),
            _track(3, f"{PREFIX}Live", album_artist=f"{PREFIX}Band", year=1999, disc=1, number=3, cover=True),
            _track(4, f"{PREFIX}Live", artist=f"{PREFIX}Band", year=None, disc=1, number=1),
            _track(5, f"{PREFIX}b-side", artist=f"{PREFIX}band", year=None, disc=None, number=None),
            _track(6, "", artist=f"{PREFIX}Solo", year=1980),
            _track(7, None, artist=f"{PREFIX}Solo", year=1970),
        ]
        db.add_all(tracks)
        db.flush()
        ids = {t.title: t.id for t in tracks}
        ours = [a for a in list_albums(db) if (a["album_artist"] or "").startswith(PREFIX)]
        assert ours == [
            {"album": f"{PREFIX}b-side", "album_artist": f"{PREFIX}band", "track_count": 1, "year": None, "cover_track_id": None},
            {"album": f"{PREFIX}Live", "album_artist": f"{PREFIX}Band", "track_count": 4, "year": 2001, "cover_track_id": ids[f"{PREFIX}3"]},
            {"album": "", "album_artist": f"{PREFIX}Solo", "track_count": 1, "year": 1980, "cover_track_id": None},
        ]
    finally:
        db.rollback()
        db.close()
