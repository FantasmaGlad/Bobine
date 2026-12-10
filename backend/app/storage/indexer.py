"""Indexing of an external library: the media of the drive are recorded in the database without being copied."""

from __future__ import annotations

import logging
import os
import uuid
from typing import Any

from app.storage.import_plan import Plan, Unit

logger = logging.getLogger(__name__)


def mounted_path(root: str, rel: str) -> str:
    """Path stored in the database: current mount point plus relative path (the same computation as the remapping)."""
    return os.path.join(root, *rel.split("/"))


def plan_index(root: str, entries: list[dict[str, str]], kind: str) -> Plan:
    """Same selection as the import (without the free space check or the import history)."""
    from app.storage.import_plan import plan_import

    return plan_import(root, entries, kind, source_id="", db=None, force=True)


def run_index_job(job_id: str, lib_id: int, root: str, plan: Plan, on_finished=lambda: None) -> dict[str, Any]:
    from app.database import SessionLocal
    from app.utils.executors import MediaPriority, media_executor
    from app.imports.import_jobs import JobCancelledError, is_job_cancelled, update_job
    from app.events.ws_manager import manager as ws_manager

    summary: dict[str, Any] = {"indexed": 0, "skipped": list(plan.skipped), "failed": [], "needs_conversion": 0, "compatibility_unknown": 0}
    update_job(job_id, stage="probing", files_total=len(plan.units), files_done=0, bytes_total=plan.total_bytes, bytes_done=0)
    first_result: int | None = None
    try:
        for index, unit in enumerate(plan.units):
            if is_job_cancelled(job_id):
                raise JobCancelledError(job_id)
            update_job(job_id, current_file=unit.title, files_done=index, progress_percent=round(100.0 * index / max(1, len(plan.units)), 1))
            try:
                with SessionLocal() as db:
                    if unit.kind == "video":
                        result = media_executor.submit(MediaPriority.IMPORT, _index_video, db, lib_id, root, unit).result()
                    elif unit.kind == "audio_course":
                        result = _index_audio_course(db, lib_id, root, unit)
                    else:
                        result = _index_radio(db, lib_id, root, unit)
                if result is None:
                    summary["skipped"].append({"path": unit.key, "reason": "already_indexed"})
                    continue
                if "reason" in result:
                    summary["skipped"].append({"path": unit.key, "reason": result["reason"]})
                    continue
                if result.get("needs_conversion"):
                    summary["needs_conversion"] += 1
                if result.get("compatibility_unknown"):
                    summary["compatibility_unknown"] += 1
                summary["indexed"] += result.get("count", 1)
                if first_result is None:
                    first_result = result["id"]
            except JobCancelledError:
                raise
            except Exception as exc:
                logger.warning("Indexation : %s : %s", unit.title, exc)
                summary["failed"].append({"path": unit.key, "code": "index_failed", "message": str(exc)})
        update_job(job_id, stage="done", result_id=first_result, details=summary, files_done=len(plan.units), progress_percent=100.0)
        if summary["indexed"]:
            ws_manager.broadcast_threadsafe({"event": "library_change", "reason": "storage_indexed"})
    except JobCancelledError:
        update_job(job_id, stage="cancelled", details=summary)
        ws_manager.broadcast_threadsafe({"event": "library_change", "reason": "storage_indexed"})
    finally:
        on_finished()
    return summary


def _needs_conversion(meta: dict[str, Any], path: str, name: str) -> bool | None:
    from app.media.rendition import compatibility

    try:
        return bool(compatibility.check_compatibility(meta, path)["needs_normalization"])
    except Exception as exc:
        logger.warning("Compatibilité non évaluée pour %s : %s", name, exc)
        return None


def _index_video(db, lib_id: int, root: str, unit: Unit):
    from app.config import settings
    from app.models import ImportSource, Video
    from app.imports.media.metadata import extract_metadata_or_unknown
    from app.media.probe.probe import UnreadableMediaError
    from app.catalog.programs import video_programs
    from app.imports.media.naming import parse_media_name
    from app.media.rendition.thumbnails import generate_thumbnail

    f = unit.files[0]
    if db.query(Video.id).filter(Video.storage_id == lib_id, Video.rel_path == f.rel).first():
        return None
    name = os.path.basename(f.absolute)
    try:
        meta = extract_metadata_or_unknown(f.absolute, name)
    except UnreadableMediaError:
        return {"reason": "unreadable"}
    if meta.get("is_drm"):
        return {"reason": "drm"}
    needs_conversion = _needs_conversion(meta, f.absolute, name)
    thumbnail = None
    try:
        os.makedirs(settings.thumbnails_dir, exist_ok=True)
        thumbnail = generate_thumbnail(f.absolute, settings.thumbnails_dir, meta.get("duration_seconds"))
    except Exception as exc:
        logger.info("Miniature impossible pour %s : %s", name, exc)
    proposed = parse_media_name(name, video_programs(db))
    video = Video(
        file_path=mounted_path(root, f.rel), title=proposed.title, program=proposed.program or None, release=proposed.release or None,
        duration_seconds=meta.get("duration_seconds"), width=meta.get("width"), height=meta.get("height"),
        codec=meta.get("codec"), thumbnail_path=thumbnail, source=ImportSource.upload,
        description=meta.get("description"), audio_channels=meta.get("audio_channels"),
        audio_codec=meta.get("audio_codec"), fps=meta.get("fps"), bitrate_kbps=meta.get("bitrate_kbps"),
        pix_fmt=meta.get("pix_fmt"), storage_id=lib_id, rel_path=f.rel,
    )
    db.add(video)
    db.commit()
    db.refresh(video)
    return {"id": video.id, "needs_conversion": bool(needs_conversion), "compatibility_unknown": needs_conversion is None}


def _index_audio_course(db, lib_id: int, root: str, unit: Unit):
    from app.models import AudioCourse, AudioTrack
    from app.catalog.programs import audio_programs
    from app.imports.media.naming import parse_media_name
    from app.imports.audio_utils import parse_track_number_and_title
    from app.media.sidecar.media_metadata import extract_audio_duration

    fresh = [f for f in unit.files if not db.query(AudioTrack.id).filter(AudioTrack.storage_id == lib_id, AudioTrack.rel_path == f.rel).first()]
    if not fresh:
        return None
    parsed = []
    for f in fresh:
        number, title = parse_track_number_and_title(os.path.basename(f.absolute))
        parsed.append((number, title, f))
    parsed.sort(key=lambda t: (t[0] is None, t[0] if t[0] is not None else 0, t[2].rel))
    proposed = parse_media_name(unit.title, audio_programs(db))
    course = AudioCourse(title=unit.title, program=proposed.program or None, release=proposed.release or None)
    db.add(course)
    db.flush()
    for position, (number, title, f) in enumerate(parsed):
        db.add(AudioTrack(
            audio_course_id=course.id, number=number, title=title or f"Piste {position + 1}", file_path=mounted_path(root, f.rel),
            duration_seconds=extract_audio_duration(f.absolute), position=position, storage_id=lib_id, rel_path=f.rel,
        ))
    db.commit()
    return {"id": course.id, "count": len(parsed)}


def _index_radio(db, lib_id: int, root: str, unit: Unit):
    from app.config import settings
    from app.models import ImportSource, RadioCoverSource, RadioTrack
    from app.media.sidecar.media_metadata import extract_embedded_cover, extract_radio_metadata
    from app.radio.track_files import needs_transcode

    f = unit.files[0]
    if db.query(RadioTrack.id).filter(RadioTrack.storage_id == lib_id, RadioTrack.rel_path == f.rel).first():
        return None
    if needs_transcode(f.absolute):
        return {"reason": "format_requires_import"}
    file_id = uuid.uuid4().hex
    meta = extract_radio_metadata(f.absolute)
    os.makedirs(settings.radio_covers_dir, exist_ok=True)
    cover = extract_embedded_cover(f.absolute, settings.radio_covers_dir, file_id)
    track = RadioTrack(
        file_path=mounted_path(root, f.rel), title=meta["title"], artist=meta["artist"], album=meta["album"],
        album_artist=meta["album_artist"], track_number=meta["track_number"], disc_number=meta["disc_number"],
        year=meta["year"], genre=meta["genre"], duration_seconds=meta["duration_seconds"], cover_path=cover,
        cover_source=RadioCoverSource.id3 if cover else RadioCoverSource.none, source=ImportSource.upload,
        storage_id=lib_id, rel_path=f.rel,
    )
    db.add(track)
    db.commit()
    db.refresh(track)
    return {"id": track.id}
