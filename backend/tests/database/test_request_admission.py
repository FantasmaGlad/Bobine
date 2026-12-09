import asyncio
from pathlib import Path

import pytest

from app.database.admission import RequestAdmission
from app.database import SessionLocal, init_db
from app.main import app
from app.models import Playlist

CLIENTS = 64
REPO_ROOT = Path(__file__).resolve().parents[3]
LAUNCHERS = ("backend/run_backend.py", "android/app/src/main/python/bobine_bootstrap.py")


def _scope(path: str) -> dict:
    return {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http", "path": path,
        "raw_path": path.encode(), "query_string": b"", "root_path": "", "headers": [(b"host", b"127.0.0.1")],
        "client": ("127.0.0.1", 50000), "server": ("127.0.0.1", 1903),
    }


async def _status(application, path: str) -> int:
    statuses: list[int] = []

    async def receive():
        await asyncio.Event().wait()

    async def send(message):
        if message["type"] == "http.response.start":
            statuses.append(message["status"])

    await application(_scope(path), receive, send)
    return statuses[0]


@pytest.fixture()
def playlists():
    init_db()
    with SessionLocal() as db:
        rows = [Playlist(name=f"Admission {index:02d}") for index in range(20)]
        db.add_all(rows)
        db.commit()
        ids = [row.id for row in rows]
    yield
    with SessionLocal() as db:
        db.query(Playlist).filter(Playlist.id.in_(ids)).delete(synchronize_session=False)
        db.commit()


def test_more_requests_than_threads_and_connections_all_answer(playlists):
    async def burst() -> list[int]:
        return await asyncio.wait_for(asyncio.gather(*(_status(app, "/api/playlists") for _ in range(CLIENTS))), timeout=20)

    assert asyncio.run(burst()) == [200] * CLIENTS


def test_requests_wait_for_a_slot_until_the_response_starts():
    running: list[int] = []
    peak: list[int] = []

    async def slow(scope, receive, send):
        running.append(1)
        peak.append(len(running))
        await asyncio.sleep(0.01)
        running.pop()
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await asyncio.sleep(0.01)
        await send({"type": "http.response.body", "body": b""})

    async def burst() -> list[int]:
        gate = RequestAdmission(slow, capacity=3)
        return await asyncio.gather(*(_status(gate, "/x") for _ in range(12)))

    assert asyncio.run(burst()) == [200] * 12
    assert max(peak) == 3


def test_a_failed_request_gives_its_slot_back():
    async def broken(scope, receive, send):
        raise RuntimeError("panne")

    async def answered(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})

    async def run() -> int:
        gate = RequestAdmission(broken, capacity=1)
        for _ in range(3):
            with pytest.raises(RuntimeError):
                await _status(gate, "/x")
        gate.app = answered
        return await asyncio.wait_for(_status(gate, "/x"), timeout=2)

    assert asyncio.run(run()) == 200


def test_a_socket_is_never_queued():
    seen: list[str] = []

    async def inner(scope, receive, send):
        seen.append(scope["type"])

    async def run() -> None:
        gate = RequestAdmission(inner, capacity=1)
        await gate._slots().acquire()
        await asyncio.wait_for(gate({"type": "websocket"}, None, None), timeout=2)

    asyncio.run(run())
    assert seen == ["websocket"]


@pytest.mark.parametrize("launcher", LAUNCHERS)
def test_no_launcher_refuses_the_connections_the_queue_holds(launcher):
    assert "limit_concurrency" not in (REPO_ROOT / launcher).read_text(encoding="utf-8")
