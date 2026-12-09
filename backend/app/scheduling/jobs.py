"""Tâches du planificateur : programmations, fins de fenêtre radio, mise à jour automatique, instantanés et purge."""

import asyncio
import json
import logging
from datetime import datetime, timezone

from apscheduler.events import EVENT_JOB_MISSED, JobEvent
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from app.database import SessionLocal
from app.database.offload import run_db, session_off_loop
from app.hardware.telemetry import purge_expired_logs_and_metrics, record_hardware_snapshot
from app.notifications import disk_watch
from app.models import (
    Schedule,
    ScheduleTargetType,
    ScheduleType,
)

from .launch import MISFIRE_GRACE_SECONDS, fire_schedule, fire_schedule_end, record_missed
from .occurrences import LOCAL_TZ, _build_cron_trigger, ensure_utc
from app.database.settings_store import get_setting

logger = logging.getLogger(__name__)


_scheduler: AsyncIOScheduler | None = None


def _job_id(schedule_id: int) -> str:
    return f"schedule-{schedule_id}"


def _job_id_end(schedule_id: int) -> str:
    return f"schedule-{schedule_id}-end"


def missed_schedule(job_id: str) -> int | None:
    """Programmation dont la tâche de lancement a été manquée ; `None` pour toute autre tâche."""
    prefix, _, schedule_id = job_id.partition("-")
    return int(schedule_id) if prefix == "schedule" and schedule_id.isdigit() else None


def _on_job_missed(event: JobEvent) -> None:
    schedule_id = missed_schedule(event.job_id)
    if schedule_id is not None:
        logger.warning(f"Programmation {schedule_id} manquée : heure passée de plus de {MISFIRE_GRACE_SECONDS} s")
        asyncio.get_running_loop().create_task(run_db(lambda db: record_missed(db, schedule_id)))


def sync_schedule_job(schedule: Schedule) -> None:
    """(Ré)enregistre le job APScheduler d'une programmation, ou le retire si elle est inactive/déjà passée."""
    if _scheduler is None:
        logger.debug(f"Scheduler non démarré : synchronisation ignorée ({_job_id(schedule.id)})")
        return

    job_id = _job_id(schedule.id)

    if not schedule.active:
        remove_schedule_job(schedule.id)
        return

    try:
        if schedule.schedule_type == ScheduleType.once:
            run_at = ensure_utc(schedule.run_at) if schedule.run_at else None
            if not run_at or run_at <= datetime.now(timezone.utc):
                remove_schedule_job(schedule.id)
                return
            trigger = DateTrigger(run_date=run_at)
        else:
            trigger = _build_cron_trigger(schedule)
    except Exception as e:
        logger.error(f"Programmation {schedule.id} ignorée : règle de récurrence invalide ({e})")
        remove_schedule_job(schedule.id)
        return

    _scheduler.add_job(
        fire_schedule,
        trigger=trigger,
        id=job_id,
        args=[schedule.id],
        replace_existing=True,
        misfire_grace_time=MISFIRE_GRACE_SECONDS,
    )
    _sync_end_job(schedule)


def _sync_end_job(schedule: Schedule) -> None:
    if _scheduler is None:
        return
    applicable = (
        schedule.active
        and schedule.target_type == ScheduleTargetType.radio_playlist
        and schedule.schedule_type == ScheduleType.recurring
    )
    if not applicable:
        remove_end_schedule_job(schedule.id)
        return

    try:
        rule = json.loads(schedule.recurrence_rule)
    except (TypeError, ValueError):
        logger.warning("Planning %s : règle de récurrence illisible, aucune heure de fin programmée", schedule.id)
        remove_end_schedule_job(schedule.id)
        return

    end_time = rule.get("end_time")
    if rule.get("mode") == "24_7" or not end_time:
        remove_end_schedule_job(schedule.id)
        return

    days = ",".join(str(d) for d in rule["days_of_week"])
    hour, minute = (int(part) for part in end_time.split(":"))
    trigger = CronTrigger(day_of_week=days, hour=hour, minute=minute, timezone=LOCAL_TZ)
    _scheduler.add_job(
        fire_schedule_end,
        trigger=trigger,
        id=_job_id_end(schedule.id),
        args=[schedule.id],
        replace_existing=True,
        misfire_grace_time=MISFIRE_GRACE_SECONDS,
    )


def remove_end_schedule_job(schedule_id: int) -> None:
    if _scheduler is None:
        return
    if _scheduler.get_job(_job_id_end(schedule_id)):
        _scheduler.remove_job(_job_id_end(schedule_id))


def remove_schedule_job(schedule_id: int) -> None:
    if _scheduler is None:
        return
    if _scheduler.get_job(_job_id(schedule_id)):
        _scheduler.remove_job(_job_id(schedule_id))
    remove_end_schedule_job(schedule_id)


def _periodic_hardware_snapshot() -> None:
    db = SessionLocal()
    try:
        record_hardware_snapshot(db)
        disk_watch.check(db)
    except Exception as e:
        logger.warning(f"Erreur enregistrement snapshot télémétrie : {e}")
    finally:
        db.close()


_AUTO_UPDATE_JOB_ID = "auto_update_check"


async def _run_auto_update_check() -> None:
    from app.updates.scheduled import run_scheduled_update_if_available

    try:
        async with session_off_loop() as db:
            await run_scheduled_update_if_available(db)
    except Exception as e:
        logger.error(f"Erreur lors de la vérification automatique de mise à jour : {e}")


def sync_auto_update_job(enabled: bool, time_str: str) -> None:
    """(Ré)enregistre ou retire le job planifié de mise à jour automatique."""
    if _scheduler is None:
        logger.debug("Scheduler non démarré : synchronisation de la mise à jour automatique ignorée")
        return
    if not enabled:
        remove_auto_update_job()
        return
    try:
        hour, minute = (int(part) for part in time_str.split(":"))
    except (ValueError, AttributeError):
        logger.warning(f"Heure de mise à jour automatique invalide ({time_str!r}) — job non programmé")
        return
    _scheduler.add_job(
        _run_auto_update_check,
        trigger=CronTrigger(hour=hour, minute=minute, timezone=LOCAL_TZ),
        id=_AUTO_UPDATE_JOB_ID,
        replace_existing=True,
        misfire_grace_time=MISFIRE_GRACE_SECONDS,
    )
    logger.info(f"Mise à jour automatique planifiée chaque jour à {hour:02d}:{minute:02d}")


def remove_auto_update_job() -> None:
    if _scheduler is None:
        return
    if _scheduler.get_job(_AUTO_UPDATE_JOB_ID):
        _scheduler.remove_job(_AUTO_UPDATE_JOB_ID)


def _periodic_purge_logs() -> None:
    db = SessionLocal()
    try:
        value = get_setting(db, "logs_retention_days")
        retention = int(value) if value and value.isdigit() else 7
        purged = purge_expired_logs_and_metrics(db, retention)
        logger.info(f"Purge automatique effectuée : {purged}")
    except Exception as e:
        logger.warning(f"Erreur purge automatique logs : {e}")
    finally:
        db.close()


def start_scheduler() -> None:
    global _scheduler
    _scheduler = AsyncIOScheduler(timezone=LOCAL_TZ)
    _scheduler.add_listener(_on_job_missed, EVENT_JOB_MISSED)
    _scheduler.start()

    _scheduler.add_job(
        _periodic_hardware_snapshot,
        trigger="interval",
        seconds=60,
        id="hardware_telemetry_snapshot",
        replace_existing=True,
    )
    _scheduler.add_job(
        _periodic_purge_logs,
        trigger=CronTrigger(hour=3, minute=0, timezone=LOCAL_TZ),
        id="purge_expired_logs",
        replace_existing=True,
    )

    db = SessionLocal()
    try:
        active_schedules = db.query(Schedule).filter(Schedule.active == True).all()
        for schedule in active_schedules:
            sync_schedule_job(schedule)
        logger.info(f"Scheduler démarré, {len(active_schedules)} programmation(s) active(s) rechargée(s)")
        record_hardware_snapshot(db)

        auto_update_time = get_setting(db, "auto_update_time")
        sync_auto_update_job(
            enabled=get_setting(db, "auto_update_enabled") == "true",
            time_str=auto_update_time if auto_update_time is not None else "03:00",
        )
    finally:
        db.close()


def scheduler_running() -> bool:
    """Vrai quand le planificateur tourne : sans lui, aucune programmation ne se déclenche."""
    return _scheduler is not None and _scheduler.running


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
