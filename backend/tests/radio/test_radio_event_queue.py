import asyncio

from fastapi.testclient import TestClient

from app.main import app
from app.radio.manager import RadioPlaybackManager, get_radio_manager
from app.radio.queue import next_position

TRACKS = [{"id": i, "title": f"T{i}", "duration_seconds": 60.0} for i in range(1, 5)]


def _recorder():
    events = []

    async def broadcast(payload):
        events.append(payload)

    return events, RadioPlaybackManager(broadcast, "radio_cable")


def test_snapshot_and_events_summarise_the_queue_without_carrying_it():
    async def run():
        events, manager = _recorder()
        await manager.load_playlist(1, "P", TRACKS, shuffle=False)
        await manager._emit("radio_position_tick")
        return events, manager.snapshot()

    (loaded, tick), snapshot = asyncio.run(run())
    for data in (loaded["data"], tick["data"], snapshot):
        assert "order" not in data
        assert (data["queue_length"], data["next_track"]["id"], data["upcoming_seconds"]) == (4, 2, 180.0)
    assert tick["data"]["index"] == 0


def test_revision_changes_only_when_the_queue_does():
    async def run():
        events, manager = _recorder()
        await manager.load_playlist(1, "P", TRACKS, shuffle=False)
        await manager._emit("radio_position_tick")
        await manager.set_volume(40)
        await manager.load_playlist(1, "P", [dict(track) for track in TRACKS], shuffle=False)
        await manager.move_in_order(3, 1)
        renamed = [{**t, "title": "Nouveau"} if t["id"] == 2 else t for t in TRACKS]
        await manager.load_playlist(1, "P", renamed, shuffle=False)
        await manager.add_to_queue({"id": 9, "title": "T9", "duration_seconds": 30.0})
        return events

    revisions = [event["data"]["queue_revision"] for event in asyncio.run(run())]
    assert [revision - revisions[0] for revision in revisions] == [0, 0, 0, 0, 1, 2, 3]


def test_next_track_and_remaining_time_follow_the_current_track():
    async def run():
        events, manager = _recorder()
        await manager.load_playlist(1, "P", TRACKS, shuffle=False)
        await manager.move_in_order(3, 1)
        await manager.jump_to(3)
        await manager.set_repeat("playlist")
        return events

    _, moved, last, looping = asyncio.run(run())
    assert (moved["data"]["next_track"]["id"], moved["data"]["upcoming_seconds"]) == (4, 180.0)
    assert (last["data"]["next_track"], last["data"]["upcoming_seconds"]) == (None, 0.0)
    assert looping["data"]["next_track"]["id"] == 1


def test_next_position_skips_missing_storage_and_wraps_on_request():
    order = [{"id": 1, "storage_id": None}, {"id": 2, "storage_id": 7}, {"id": 3, "storage_id": None}]
    plugged = lambda storage: storage is None
    assert next_position(order, 0, False, plugged) == 2
    assert next_position(order, 2, False, plugged) is None
    assert next_position(order, 2, True, plugged) == 0
    assert next_position([order[0]], 0, True, plugged) == 0
    assert next_position([], 0, True, plugged) is None
    assert next_position(order, 0, True, lambda storage: False) is None


class _Counted(dict):
    reads = 0

    def values(self):
        _Counted.reads += 1
        return super().values()

    def get(self, key, default=None):
        _Counted.reads += 1
        return super().get(key, default)

    def __eq__(self, other):
        _Counted.reads += 1
        return super().__eq__(other)


def test_position_tick_reads_only_the_following_track_of_an_unchanged_queue():
    async def run():
        _, manager = _recorder()
        await manager.load_playlist(1, "P", [_Counted(track) for track in TRACKS], shuffle=False)
        await manager.set_repeat("track")
        _Counted.reads = 0
        await manager._emit("radio_position_tick")
        return _Counted.reads

    assert asyncio.run(run()) == 1


def test_queue_route_pages_the_queue_with_its_total():
    client = TestClient(app)
    manager = get_radio_manager("radio_cable")
    before = dict(manager.state)
    tracks = [{"id": i, "title": f"T{i}", "duration_seconds": 60.0, "storage_id": None} for i in range(1, 251)]
    try:
        asyncio.run(manager.load_playlist(1, "P", tracks, shuffle=False, start_paused=True))
        default = client.get("/api/outputs/cable/radio/queue")
        page = client.get("/api/outputs/cable/radio/queue", params={"offset": 248, "limit": 50})
        state = client.get("/api/outputs/cable").json()["radio"]
    finally:
        manager.state.update(before)
        manager._clock.reset()
    assert default.headers["x-total-count"] == "250" and [t["id"] for t in default.json()] == list(range(1, 101))
    assert page.headers["x-total-count"] == "250" and [t["title"] for t in page.json()] == ["T249", "T250"]
    assert "order" not in state and state["queue_length"] == 250 and state["next_track"]["id"] == 2
    assert client.get("/api/outputs/cable/radio/queue", params={"limit": 1001}).status_code == 422
    assert client.get("/api/outputs/unknown/radio/queue").status_code == 404
