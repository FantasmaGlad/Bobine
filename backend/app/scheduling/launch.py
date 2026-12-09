"""Lancement d'une cible programmée sur son canal, règles de priorité entre programmation, lecture manuelle et coach."""

import logging
from datetime import datetime, timedelta, timezone

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.config import settings
from app.database.offload import session_off_loop
from app.events.activity_log import log_activity
from app.api.contract import DEFAULT_CHANNEL
from app.models import (
    OverrideAction,
    PlaybackState,
    Playlist,
    Schedule,
    ScheduleOverride,
    ScheduleTargetType,
    ScheduleType,
    Video,
)
from app.playback.constants import PlaybackStateEnum
from app.playback.manager import get_playback_manager
from app.outputs import DEFAULT_OUTPUT, get_output, output_of_radio, radio_channel_of
from app.scheduling import launch_store as scheduled_launch_store
from app.scheduling.offsets import playback_offset, playlist_resume_point
from app.videos.describe import video_details, video_item
from app.settings.display_switch import apply_display_output

from .interrupted import interrupted_changed
from .occurrences import LOCAL_TZ, resolve_target_title
from .radio import _launch_radio_target, _radio_output_is_audible, _revert_radio_to_default

logger = logging.getLogger(__name__)


MISFIRE_GRACE_SECONDS = 60


def scheduled_target_unavailable(db: Session, target_type: ScheduleTargetType, target_id: int) -> bool:
    """Vrai si la cible vidéo/playlist d'une programmation n'a AUCUN média lisible (support externe absent)."""
    if target_type == ScheduleTargetType.video:
        video = db.query(Video).filter(Video.id == target_id).first()
        return video is not None and not video.available
    if target_type == ScheduleTargetType.playlist:
        playlist = db.query(Playlist).filter(Playlist.id == target_id).first()
        if playlist is None or not playlist.items:
            return False
        return not any(item.video.available for item in playlist.items if item.video)
    return False


def _record_outcome(db: Session, event: str, target_type: ScheduleTargetType, target_id: int) -> None:
    title, _ = resolve_target_title(db, target_type, target_id)
    log_activity(db, event, title or f"{target_type.value} {target_id}")


def record_missed(db: Session, schedule_id: int) -> None:
    """Programmation dont l'heure est passée sans que le planificateur l'ait déclenchée."""
    schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if schedule is not None:
        _record_outcome(db, "schedule_not_launched", schedule.target_type, schedule.target_id)


async def _launch_radio(db: Session, target_id: int, channel: str) -> None:
    radio_channel = radio_channel_of(channel)
    screen = output_of_radio(radio_channel).id
    paused = False
    if not await run_in_threadpool(_radio_output_is_audible, db, radio_channel):
        if get_playback_manager(screen).snapshot()["state"] == PlaybackStateEnum.coach_mode.value:
            paused = True
            logger.info(f"Programmation radio ({radio_channel}) : mode coach actif, playlist chargée en pause "
                        "sans basculer l'écran câblé")
        else:
            logger.info(f"Programmation radio ({radio_channel}) : l'écran câblé passe sur Radio")
            await apply_display_output(db, screen, "radio", activate_radio=False)
    await _launch_radio_target(db, target_id, radio_channel, start_paused=paused)


def _replace_saved_state(db: Session, channel: str, **fields) -> None:
    db.query(PlaybackState).filter(PlaybackState.channel == channel).delete()
    db.add(PlaybackState(channel=channel, **fields))
    db.commit()
    interrupted_changed(channel)


_IDLE_STATES = (PlaybackStateEnum.waiting.value, PlaybackStateEnum.offline.value, PlaybackStateEnum.playlist_waiting.value)


def _manual_video_active(current: dict) -> bool:
    return (current["current_video"] is not None and current["state"] not in _IDLE_STATES
            and not current.get("scheduled_launch", False))


def _video_launch(db: Session, target_id: int, channel: str, resumed_from: datetime | None) -> dict | None:
    video = db.query(Video).filter(Video.id == target_id).first()
    if not video:
        logger.warning(f"Cible programmée introuvable : vidéo {target_id}")
        return None
    start_position = 0.0
    if resumed_from is not None:
        offset = playback_offset(resumed_from, datetime.now(timezone.utc), video.duration_seconds)
        if offset is None:
            logger.info(f"Reprise ({channel}) : la vidéo {target_id} est terminée, rien à relancer")
            scheduled_launch_store.close(db, channel)
            return None
        start_position = offset
    return {"args": (video.id, video.title, video.duration_seconds, video.program),
            "kwargs": {**video_details(video), "start_position": start_position}}


async def _launch_video(db: Session, manager, target_id: int, channel: str, resumed_from: datetime | None) -> bool:
    launch = await run_in_threadpool(_video_launch, db, target_id, channel, resumed_from)
    if launch is None:
        return False
    await manager.load(*launch["args"], **launch["kwargs"], launch_type="schedule", scheduled=True)
    return True


def _playlist_launch(db: Session, target_id: int, channel: str, resumed_from: datetime | None) -> dict | None:
    playlist = db.query(Playlist).filter(Playlist.id == target_id).first()
    if not playlist:
        logger.warning(f"Cible programmée introuvable : playlist {target_id}")
        return None
    items = [video_item(item.video) for item in sorted(playlist.items, key=lambda item: item.position)
             if item.video.available]
    start_index, start_position = 0, 0.0
    if resumed_from is not None:
        elapsed = (datetime.now(timezone.utc) - resumed_from).total_seconds()
        point = playlist_resume_point([item["duration_seconds"] for item in items],
                                      float(settings.wait_time_between_courses), elapsed)
        if point is None:
            logger.info(f"Reprise ({channel}) : la playlist {target_id} est terminée, rien à relancer")
            scheduled_launch_store.close(db, channel)
            return None
        start_index, start_position = point
    return {"args": (playlist.id, playlist.name, items), "kwargs": {"start_index": start_index, "start_position": start_position}}


async def _launch_playlist(db: Session, manager, target_id: int, channel: str, resumed_from: datetime | None) -> bool:
    launch = await run_in_threadpool(_playlist_launch, db, target_id, channel, resumed_from)
    if launch is None:
        return False
    await manager.load_playlist(*launch["args"], scheduled=True, **launch["kwargs"])
    return True


async def launch_target(
    db: Session, target_type: ScheduleTargetType, target_id: int, channel: str = DEFAULT_CHANNEL,
    resumed_from: datetime | None = None,
) -> None:
    """Lance la cible d'une programmation sur l'état de lecture de SON canal (un planning par canal, zéro interférence entre les deux lectures)."""
    if target_type == ScheduleTargetType.radio_playlist:
        await _launch_radio(db, target_id, channel)
        await run_in_threadpool(_record_outcome, db, "schedule_launched", target_type, target_id)
        return
    manager = get_playback_manager(channel)
    current = manager.snapshot()
    label = f"{target_type.value} {target_id}"
    if await run_in_threadpool(scheduled_target_unavailable, db, target_type, target_id):
        logger.warning(f"Programmation ({label}) non lancée : support externe indisponible")
        await run_in_threadpool(_record_outcome, db, "schedule_not_launched", target_type, target_id)
        return
    if current["state"] == PlaybackStateEnum.coach_mode.value:
        await run_in_threadpool(_replace_saved_state, db, channel, target_type=target_type.value, target_id=target_id,
                                cause="coach_priority")
        logger.info(f"Programmation ({label}) reportée : mode audio coach actif")
        return
    if _manual_video_active(current):
        if not (get_output(channel) or DEFAULT_OUTPUT).schedule_first:
            logger.info(f"Programmation ({label}) annulée : lecture manuelle en cours sur le canal réseau (priorité au manuel)")
            return
        await run_in_threadpool(_replace_saved_state, db, channel, video_id=current["current_video"]["id"],
                                position_seconds=current["position_seconds"], cause="schedule")
    launch = _launch_video if target_type == ScheduleTargetType.video else _launch_playlist
    if not await launch(db, manager, target_id, channel, resumed_from):
        return
    await run_in_threadpool(scheduled_launch_store.remember, db, channel, target_type.value, target_id,
                            resumed_from or datetime.now(timezone.utc))
    manager.note_scheduled_launch_recorded()
    if resumed_from is None:
        await run_in_threadpool(_record_outcome, db, "schedule_launched", target_type, target_id)


def _due_target(db: Session, schedule_id: int) -> tuple[ScheduleTargetType, int, str] | None:
    schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if not schedule or not schedule.active:
        return None
    target_type, target_id, channel = schedule.target_type, schedule.target_id, schedule.channel or DEFAULT_CHANNEL
    if schedule.schedule_type == ScheduleType.recurring:
        today = (datetime.now(LOCAL_TZ) - timedelta(seconds=MISFIRE_GRACE_SECONDS)).date()
        overrides = db.query(ScheduleOverride).filter(ScheduleOverride.schedule_id == schedule.id).all()
        match = next((o for o in overrides if o.occurrence_date.date() == today), None)
        if match:
            if match.action == OverrideAction.cancelled:
                logger.info(f"Programmation {schedule.id} : occurrence du {today} annulée (override), non lancée")
                return None
            target_type, target_id = match.replacement_target_type, match.replacement_target_id
    else:
        schedule.active = False
        db.commit()
    return target_type, target_id, channel


async def fire_schedule(schedule_id: int) -> None:
    """Callback APScheduler déclenché à l'heure d'une programmation."""
    async with session_off_loop() as db:
        due = await run_in_threadpool(_due_target, db, schedule_id)
        if due is not None:
            await launch_target(db, *due)


def _active_schedule_channel(db: Session, schedule_id: int) -> tuple[str | None] | None:
    schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    return (schedule.channel,) if schedule and schedule.active else None


async def fire_schedule_end(schedule_id: int) -> None:
    """Callback APScheduler déclenché à la FIN d'une fenêtre radio : retour à la playlist d'ambiance par défaut."""
    async with session_off_loop() as db:
        found = await run_in_threadpool(_active_schedule_channel, db, schedule_id)
        if found is not None:
            await _revert_radio_to_default(db, radio_channel_of(found[0]))
