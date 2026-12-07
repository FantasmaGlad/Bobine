import asyncio
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

from app.database import SessionLocal, engine, init_db
from app.main import app
from app.models import AudioCourse, AudioTrack, Background, ImportSource, RadioAnnouncement, RadioTrack, Video, VideoSubtitle

ROWS = (AudioTrack, AudioCourse, RadioTrack, RadioAnnouncement, VideoSubtitle, Video, Background)


@pytest.fixture()
def streams(tmp_path):
    init_db()
    media = tmp_path / "stream.bin"
    media.write_bytes(b"\0" * 300_000)
    file_path = str(media)
    with SessionLocal() as db:
        course = AudioCourse(title="Flux cours")
        video = Video(file_path=file_path, title="Flux vidéo", duration_seconds=60.0, source=ImportSource.upload)
        radio = RadioTrack(file_path=file_path, title="Flux radio", cover_path=file_path, source=ImportSource.upload)
        announcement = RadioAnnouncement(file_path=file_path, description="Flux rappel")
        background = Background(file_path=file_path, title="Flux fond")
        db.add_all([course, video, radio, announcement, background])
        db.flush()
        track = AudioTrack(audio_course_id=course.id, number=1, title="Flux piste", file_path=file_path, position=0)
        subtitle = VideoSubtitle(video_id=video.id, file_path=file_path)
        db.add_all([track, subtitle])
        db.commit()
        created = [(type(row), row.id) for row in (track, course, radio, announcement, subtitle, video, background)]
        paths = [
            f"/api/audio/tracks/{track.id}/stream", f"/api/radio/tracks/{radio.id}/stream", f"/api/radio/tracks/{radio.id}/cover",
            f"/api/radio/announcements/{announcement.id}/stream", f"/api/videos/{video.id}/stream",
            f"/api/videos/{video.id}/subtitles/{subtitle.id}/vtt", f"/api/backgrounds/{background.id}/stream",
        ]
    yield paths
    with SessionLocal() as db:
        for model, row_id in created:
            db.query(model).filter(model.id == row_id).delete()
        db.commit()


async def _connections_held_while_sending(path: str) -> tuple[int, list[int]]:
    held: list[int] = []
    statuses: list[int] = []

    async def receive():
        await asyncio.Event().wait()

    async def send(message):
        if message["type"] == "http.response.start":
            statuses.append(message["status"])
        if message["type"] == "http.response.body" and message.get("body"):
            held.append(engine.pool.checkedout())

    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http", "path": path,
        "raw_path": path.encode(), "query_string": b"", "root_path": "", "headers": [(b"host", b"127.0.0.1")],
        "client": ("127.0.0.1", 50000), "server": ("127.0.0.1", 1903),
    }
    await app(scope, receive, send)
    return statuses[0], held


def test_a_stream_holds_no_database_connection_while_it_is_sent(streams):
    for path in streams:
        status, held = asyncio.run(_connections_held_while_sending(path))
        assert status == 200, path
        assert held and set(held) == {0}, path
