import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

from fastapi.testclient import TestClient

from app.database import SessionLocal, init_db
from app.main import app
from app.models import AudioCourse, Background, ImportSource, Playlist, PlaylistItem, Schedule, ScheduleTargetType, ScheduleType, Video, Visual
from app.paths.names import file_name

STORED = {"posix": "/var/lib/bobine/thumbnails/names_a.jpg", "windows": "C:\\Users\\club\\AppData\\Bobine\\thumbnails\\names_b.jpg"}


def test_file_name_reads_paths_of_every_system():
    assert file_name(STORED["posix"]) == "names_a.jpg"
    assert file_name(STORED["windows"]) == "names_b.jpg"
    assert file_name("names_c.jpg") == "names_c.jpg"
    assert file_name(None) is None and file_name("") is None


@pytest.fixture
def library():
    init_db()
    run_at = datetime.now(timezone.utc) + timedelta(hours=1)
    with SessionLocal() as db:
        videos = [Video(file_path=f"data/test_videos/names_{kind}.mp4", title=f"Names {kind}", duration_seconds=60.0,
                        source=ImportSource.upload, thumbnail_path=path) for kind, path in STORED.items()]
        assets = [Background(file_path="data/test_videos/names_bg.mp4", title="Names fond", thumbnail_path=STORED["posix"]),
                  Visual(file_path="data/test_videos/names_visual.png", title="Names visuel", thumbnail_path=STORED["windows"])]
        playlist = Playlist(name="Names playlist")
        db.add_all([*videos, *assets, playlist])
        db.flush()
        course = AudioCourse(title="Names cours", background_id=assets[0].id)
        links = [PlaylistItem(playlist_id=playlist.id, video_id=videos[1].id, position=0)]
        plans = [Schedule(target_type=kind, target_id=target.id, schedule_type=ScheduleType.once, run_at=run_at, channel="cable")
                 for kind, target in ((ScheduleTargetType.video, videos[0]), (ScheduleTargetType.playlist, playlist))]
        db.add_all([course, *links, *plans])
        db.commit()
        rows = [(type(row), row.id) for row in (*plans, *links, course, playlist, *assets, *videos)]
        window = {"start": (run_at - timedelta(hours=2)).isoformat(), "end": (run_at + timedelta(hours=2)).isoformat()}
        yield {"video": videos[0].id, "playlist": playlist.id, "window": window}
    with SessionLocal() as db:
        for model, ident in rows:
            db.query(model).filter(model.id == ident).delete(synchronize_session=False)
        db.commit()


def _thumbnails(value, found):
    if isinstance(value, dict):
        for key, inner in value.items():
            if key.endswith("thumbnail_path") and inner:
                found.append(inner)
            _thumbnails(inner, found)
    elif isinstance(value, list):
        for inner in value:
            _thumbnails(inner, found)
    return found


def test_every_answer_gives_thumbnails_by_file_name(library):
    client = TestClient(app)
    paths = ["/api/videos", f"/api/videos/{library['video']}", "/api/backgrounds", "/api/visuals", "/api/playlists",
             f"/api/playlists/{library['playlist']}", "/api/audio", "/api/schedule"]
    for path, params in [(path, None) for path in paths] + [("/api/schedule/occurrences", library["window"])]:
        answer = client.get(path, params=params)
        assert answer.status_code == 200, path
        names = _thumbnails(answer.json(), [])
        assert {"names_a.jpg", "names_b.jpg"} & set(names), (path, names)
        assert not [name for name in names if "/" in name or "\\" in name], (path, names)


def _strings(value, key, found):
    if isinstance(value, dict):
        for name, inner in value.items():
            _strings(inner, name, found)
    elif isinstance(value, list):
        for inner in value:
            _strings(inner, key, found)
    elif isinstance(value, str):
        found.append((key, value))
    return found


def test_no_answer_gives_a_stored_or_data_folder_path(library):
    import tempfile

    client = TestClient(app)
    folders = ("data/test_videos/", str(Path("data").resolve()), tempfile.gettempdir())
    paths = ["/api/videos", f"/api/videos/{library['video']}", "/api/backgrounds", "/api/visuals", "/api/config", "/api/config/export",
             "/api/diagnostics/import", "/api/diagnostics/system", "/api/settings/storage"]
    for path in paths:
        answer = client.get(path)
        assert answer.status_code == 200, path
        strings = _strings(answer.json(), None, [])
        assert not [key for key, _ in strings if key in ("file_path", "path", "mirror_dir")], path
        assert not [(key, text) for key, text in strings if any(folder in text for folder in folders)], path
    names = {row["file_name"] for row in client.get("/api/videos").json()}
    assert {"names_posix.mp4", "names_windows.mp4"} <= names
    assert client.get("/api/diagnostics/import").json()["ffmpeg"]["name"]
