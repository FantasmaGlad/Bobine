"""Occurrences du planning : récurrences développées, annulations et remplacements résolus (aucun effet de bord)."""

import json
from collections.abc import Callable
from datetime import date, datetime, timezone

from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session, selectinload
from tzlocal import get_localzone

from app.api.contract import DEFAULT_CHANNEL
from app.models import (
    OverrideAction,
    Playlist,
    PlaylistItem,
    RadioPlaylist,
    RadioPlaylistItem,
    Schedule,
    ScheduleOverride,
    ScheduleTargetType,
    ScheduleType,
    Video,
)

LOCAL_TZ = get_localzone()

_MAX_OCCURRENCES_PER_SCHEDULE = 1000


def ensure_utc(value: datetime) -> datetime:
    """SQLite ne conserve pas le fuseau des datetimes stockés : tout instant passe en UTC, un instant sans fuseau est réputé UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _build_cron_trigger(schedule: Schedule) -> CronTrigger:
    rule = json.loads(schedule.recurrence_rule)
    days = ",".join(str(d) for d in rule["days_of_week"])
    hour, minute = (int(part) for part in rule["time"].split(":"))
    return CronTrigger(day_of_week=days, hour=hour, minute=minute, timezone=LOCAL_TZ)


def resolve_target_title(
    db: Session, target_type: ScheduleTargetType, target_id: int
) -> tuple[str | None, str | None]:
    """Titre + programme d'une cible de programmation, pour l'affichage (planning, overrides)."""
    if target_type == ScheduleTargetType.video:
        video = db.query(Video).filter(Video.id == target_id).first()
        return (video.title, video.program) if video else (None, None)
    if target_type == ScheduleTargetType.radio_playlist:
        radio_playlist = db.query(RadioPlaylist).filter(RadioPlaylist.id == target_id).first()
        return (radio_playlist.name, None) if radio_playlist else (None, None)
    playlist = db.query(Playlist).filter(Playlist.id == target_id).first()
    return (playlist.name, None) if playlist else (None, None)


def resolve_target_display(db: Session, target_type: ScheduleTargetType, target_id: int) -> dict:
    """Titre/programme/durée/miniature d'une cible de programmation, pour le planning visuel."""
    if target_type == ScheduleTargetType.video:
        video = db.query(Video).filter(Video.id == target_id).first()
        if not video:
            return {"title": None, "program": None, "duration_seconds": None, "thumbnail_path": None, "cover_track_id": None}
        return {
            "title": video.title,
            "program": video.program,
            "duration_seconds": video.duration_seconds,
            "thumbnail_path": video.thumbnail_path,
            "cover_track_id": None,
        }
    if target_type == ScheduleTargetType.radio_playlist:
        radio_playlist = (
            db.query(RadioPlaylist).options(selectinload(RadioPlaylist.items).selectinload(RadioPlaylistItem.track))
            .filter(RadioPlaylist.id == target_id).first()
        )
        if not radio_playlist:
            return {"title": None, "program": None, "duration_seconds": None, "thumbnail_path": None, "cover_track_id": None}
        items = sorted(radio_playlist.items, key=lambda it: it.position)
        cover_track_id = next((it.track.id for it in items if it.track and it.track.cover_path), None)
        return {
            "title": radio_playlist.name,
            "program": None,
            "duration_seconds": None,
            "thumbnail_path": None,
            "cover_track_id": cover_track_id,
        }
    playlist = (
        db.query(Playlist).options(selectinload(Playlist.items).selectinload(PlaylistItem.video))
        .filter(Playlist.id == target_id).first()
    )
    if not playlist:
        return {"title": None, "program": None, "duration_seconds": None, "thumbnail_path": None, "cover_track_id": None}
    items = sorted(playlist.items, key=lambda it: it.position)
    first_thumbnail = next((it.video.thumbnail_path for it in items if it.video and it.video.thumbnail_path), None)
    total_duration = sum((it.video.duration_seconds or 0.0) for it in items if it.video)
    return {
        "title": playlist.name,
        "program": None,
        "duration_seconds": total_duration,
        "thumbnail_path": first_thumbnail,
        "cover_track_id": None,
    }


def _window(schedule: Schedule) -> tuple[str | None, bool]:
    if not schedule.recurrence_rule:
        return None, False
    rule = json.loads(schedule.recurrence_rule)
    return rule.get("end_time"), rule.get("mode") == "24_7"


DisplayOf = Callable[[ScheduleTargetType, int], dict]


def _display_cache(db: Session) -> DisplayOf:
    displays: dict[tuple[ScheduleTargetType, int], dict] = {}

    def display_of(target_type: ScheduleTargetType, target_id: int) -> dict:
        key = (target_type, target_id)
        if key not in displays:
            displays[key] = resolve_target_display(db, target_type, target_id)
        return displays[key]

    return display_of


def _occurrence(display_of: DisplayOf, schedule: Schedule, run_at: datetime, override: ScheduleOverride | None) -> dict:
    replaced = override is not None and override.action == OverrideAction.replaced
    cancelled = override is not None and override.action == OverrideAction.cancelled
    target_type = override.replacement_target_type if replaced else schedule.target_type
    target_id = override.replacement_target_id if replaced else schedule.target_id
    display = display_of(target_type, target_id)
    end_time, is_24_7 = _window(schedule)
    return {
        "schedule_id": schedule.id,
        "channel": schedule.channel or DEFAULT_CHANNEL,
        "schedule_type": schedule.schedule_type,
        "run_at": run_at,
        "target_type": target_type,
        "target_id": target_id,
        **{key: display[key] for key in ("title", "program", "duration_seconds", "thumbnail_path", "cover_track_id")},
        "end_time": end_time,
        "is_24_7": is_24_7,
        "is_override": replaced or cancelled,
        "override_action": override.action if replaced or cancelled else None,
        "override_id": override.id if replaced or cancelled else None,
    }


def _fire_times(schedule: Schedule, start: datetime, end: datetime):
    trigger = _build_cron_trigger(schedule)
    fire_time = trigger.get_next_fire_time(None, start)
    for _ in range(_MAX_OCCURRENCES_PER_SCHEDULE):
        if fire_time is None or fire_time > end:
            return
        yield fire_time
        fire_time = trigger.get_next_fire_time(fire_time, fire_time)


def expand_occurrences(
    db: Session, schedules: list[Schedule], start: datetime, end: datetime
) -> list[dict]:
    """Développe une liste de programmations actives en occurrences concrètes dans l'intervalle [start, end], overrides résolus."""
    if not schedules:
        return []
    overrides = db.query(ScheduleOverride).filter(ScheduleOverride.schedule_id.in_([s.id for s in schedules])).all()
    by_key: dict[tuple[int, date], ScheduleOverride] = {(o.schedule_id, o.occurrence_date.date()): o for o in overrides}
    display_of = _display_cache(db)
    results: list[dict] = []
    for schedule in schedules:
        if schedule.schedule_type == ScheduleType.once:
            run_at = ensure_utc(schedule.run_at) if schedule.run_at else None
            if run_at and start <= run_at <= end:
                results.append(_occurrence(display_of, schedule, run_at, None))
            continue
        results += [_occurrence(display_of, schedule, fire_time, by_key.get((schedule.id, fire_time.date())))
                    for fire_time in _fire_times(schedule, start, end)]
    results.sort(key=lambda o: o["run_at"])
    return results
