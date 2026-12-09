import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger

from app.database import SessionLocal, init_db
from app.events.ws_manager import PING_INTERVAL_SECONDS, ConnectionManager
from app.imports.import_jobs import create_job, update_job
from app.models import ActivityLog, ImportSource, Schedule, ScheduledLaunch, ScheduleTargetType, ScheduleType, Video
from app.notifications import disk_watch, output_watch
from app.playback.manager import get_playback_manager, init_playback_managers
from app.radio.manager import get_radio_manager, init_radio_managers
from app.scheduling import jobs
from app.scheduling.launch import MISFIRE_GRACE_SECONDS, launch_target, record_missed
from app.settings import ui_language
from app.storage import verified_copy


async def _silent(payload, channel="cable"):
    return None


@pytest.fixture()
def db(monkeypatch):
    from app.playback import manager as playback_module
    from app.radio import manager as radio_module

    init_db()
    monkeypatch.setattr(playback_module, "_managers", dict(playback_module._managers))
    monkeypatch.setattr(radio_module, "_managers", dict(radio_module._managers))
    init_playback_managers(_silent)
    init_radio_managers(_silent)
    with SessionLocal() as session:
        session.query(ActivityLog).delete()
        session.commit()
        yield session
        for model in (ActivityLog, ScheduledLaunch, Schedule, Video):
            session.query(model).delete()
        session.commit()


@pytest.fixture()
def course(db):
    video = Video(file_path="data/test_videos/notice.mp4", title="RPM 98", duration_seconds=2700.0, source=ImportSource.upload)
    db.add(video)
    db.commit()
    return video


def recorded(db) -> list[tuple[str, str | None]]:
    db.expire_all()
    return [(row.event_type, row.detail) for row in db.query(ActivityLog).order_by(ActivityLog.id)]


def test_a_scheduled_course_that_starts_is_recorded_as_launched(db, course):
    asyncio.run(launch_target(db, ScheduleTargetType.video, course.id, "cable"))
    assert ("schedule_launched", "RPM 98") in recorded(db)


def test_a_course_resumed_after_a_restart_is_not_recorded_again(db, course):
    started = datetime.now(timezone.utc) - timedelta(minutes=5)
    asyncio.run(launch_target(db, ScheduleTargetType.video, course.id, "cable", resumed_from=started))
    assert get_playback_manager("cable").snapshot()["state"] == "playing"
    assert [event for event, _ in recorded(db) if event.startswith("schedule_")] == []


def test_a_scheduled_course_on_an_absent_drive_is_recorded_as_not_launched(db, course, monkeypatch):
    monkeypatch.setattr(Video, "available", property(lambda self: False))
    asyncio.run(launch_target(db, ScheduleTargetType.video, course.id, "cable"))
    assert recorded(db) == [("schedule_not_launched", "RPM 98")]
    assert get_playback_manager("cable").snapshot()["state"] == "waiting"


@pytest.mark.parametrize("job_id, schedule_id", [
    ("schedule-12", 12), ("schedule-12-end", None), ("hardware_telemetry_snapshot", None), ("auto_update_check", None),
])
def test_only_the_launch_job_of_a_schedule_counts_as_a_missed_course(job_id, schedule_id):
    assert jobs.missed_schedule(job_id) == schedule_id


def test_a_missed_schedule_is_recorded_with_the_name_of_its_course(db, course):
    schedule = Schedule(target_type=ScheduleTargetType.video, target_id=course.id, schedule_type=ScheduleType.once)
    db.add(schedule)
    db.commit()
    record_missed(db, schedule.id)
    record_missed(db, schedule.id + 1000)
    assert recorded(db) == [("schedule_not_launched", "RPM 98")]


def test_the_scheduler_reports_a_launch_whose_time_passed_beyond_the_grace(db, course, monkeypatch):
    schedule = Schedule(target_type=ScheduleTargetType.video, target_id=course.id, schedule_type=ScheduleType.once)
    db.add(schedule)
    db.commit()
    launched = []

    async def scenario() -> None:
        loop, reported = asyncio.get_running_loop(), asyncio.Event()

        def record_then_tell(session, schedule_id: int) -> None:
            record_missed(session, schedule_id)
            loop.call_soon_threadsafe(reported.set)

        async def launch(schedule_id: int) -> None:
            launched.append(schedule_id)

        monkeypatch.setattr(jobs, "record_missed", record_then_tell)
        scheduler = AsyncIOScheduler(timezone=timezone.utc)
        scheduler.add_listener(jobs._on_job_missed, jobs.EVENT_JOB_MISSED)
        scheduler.start()
        late = datetime.now(timezone.utc) - timedelta(seconds=2 * MISFIRE_GRACE_SECONDS)
        scheduler.add_job(launch, trigger=DateTrigger(run_date=late), id=f"schedule-{schedule.id}", args=[schedule.id],
                          misfire_grace_time=MISFIRE_GRACE_SECONDS)
        try:
            await asyncio.wait_for(reported.wait(), timeout=30)
        finally:
            scheduler.shutdown(wait=False)

    asyncio.run(scenario())
    assert (launched, recorded(db)) == ([], [("schedule_not_launched", "RPM 98")])


def test_the_running_scheduler_listens_for_missed_launches(db):
    async def scenario() -> list:
        jobs.start_scheduler()
        try:
            return [callback for callback, mask in jobs._scheduler._listeners if mask & jobs.EVENT_JOB_MISSED]
        finally:
            jobs.stop_scheduler()

    assert asyncio.run(scenario()) == [jobs._on_job_missed]


def test_a_failed_import_is_recorded_under_the_name_of_its_file(db):
    update_job(create_job("video", "cours.mp4"), stage="error", error="ffmpeg a échoué")
    update_job(create_job("video", "brut.mp4", title="Yoga doux"), stage="error", error="ffmpeg a échoué")
    assert recorded(db) == [("import_failed", "cours.mp4"), ("import_failed", "Yoga doux")]


@pytest.mark.parametrize("stage", ["probing", "normalizing", "done", "cancelled"])
def test_an_import_that_does_not_fail_records_no_failure(db, stage):
    update_job(create_job("video", "cours.mp4"), stage=stage)
    assert recorded(db) == []


def test_low_disk_space_is_recorded_once_until_space_comes_back(db, monkeypatch):
    monkeypatch.setattr(disk_watch, "_low", False)
    below, above = verified_copy.RESERVE_BYTES - 1, verified_copy.RESERVE_BYTES
    for free in (above, below, below, 0, above, 512 * 1024**2):
        disk_watch.check(db, lambda free=free: free)
    megabytes = below // 1024**2
    assert recorded(db) == [("disk_space_low", f"{megabytes} MiB"), ("disk_space_low", "512 MiB")]


class Wait:
    def __init__(self, during=lambda: None):
        self.asked, self.during = [], during

    async def __call__(self, seconds: float) -> None:
        self.asked.append(seconds)
        self.during()


def playing(channel: str) -> None:
    manager = get_radio_manager(channel) if channel.startswith("radio") else get_playback_manager(channel)
    manager.state["state"] = "playing"


@pytest.mark.parametrize("channel, name", [("cable", "Câblé"), ("network", "Réseau 1"), ("radio_cable", "Radio câblée")])
def test_an_output_left_without_a_screen_during_playback_is_recorded(db, channel, name):
    playing(channel)
    wait = Wait()
    asyncio.run(output_watch.last_screen_left(channel, lambda asked: 0, wait))
    assert (wait.asked, recorded(db)) == ([PING_INTERVAL_SECONDS], [("output_lost", name)])


def test_the_lost_output_is_named_in_the_language_served(db):
    playing("cable")
    ui_language.set_served("en")
    try:
        asyncio.run(output_watch.last_screen_left("cable", lambda asked: 0, Wait()))
    finally:
        ui_language.set_served(ui_language.DEFAULT_LANGUAGE)
    assert recorded(db) == [("output_lost", "Wired")]


def test_a_screen_that_comes_back_in_time_is_not_a_lost_output(db):
    playing("cable")
    screens = [0]
    wait = Wait(lambda: screens.__setitem__(0, 1))
    asyncio.run(output_watch.last_screen_left("cable", lambda asked: screens[0], wait))
    assert (wait.asked, recorded(db)) == ([PING_INTERVAL_SECONDS], [])


def test_playback_stopped_while_the_screen_is_away_is_not_a_lost_output(db):
    playing("cable")
    wait = Wait(lambda: get_playback_manager("cable").state.__setitem__("state", "waiting"))
    asyncio.run(output_watch.last_screen_left("cable", lambda asked: 0, wait))
    assert recorded(db) == []


def test_a_screen_that_leaves_an_idle_output_is_not_watched(db):
    wait = Wait()
    asyncio.run(output_watch.last_screen_left("cable", lambda asked: 0, wait))
    assert (wait.asked, recorded(db)) == ([], [])


def test_an_output_is_watched_once_while_its_screen_flickers(db):
    playing("cable")
    inner = Wait()

    async def scenario() -> None:
        async def leave_again(seconds: float) -> None:
            await output_watch.last_screen_left("cable", lambda asked: 0, inner)

        await output_watch.last_screen_left("cable", lambda asked: 0, leave_again)

    asyncio.run(scenario())
    assert (inner.asked, recorded(db)) == ([], [("output_lost", "Câblé")])


class Screen:
    client = None

    async def send_json(self, message) -> None:
        self.sent = message


def test_the_last_screen_of_an_output_starts_the_watch(db, monkeypatch):
    left = []

    async def watch(channel, screens) -> None:
        left.append((channel, screens(channel)))

    monkeypatch.setattr(output_watch, "last_screen_left", watch)

    async def scenario() -> None:
        manager, first, second = ConnectionManager(), Screen(), Screen()
        await manager.register_kiosk(first, "network", "a")
        await manager.register_kiosk(second, "network", "b")
        await manager._unregister_kiosk(first)
        assert left == []
        await manager._unregister_kiosk(second)

    asyncio.run(scenario())
    assert left == [("network", 0)]
