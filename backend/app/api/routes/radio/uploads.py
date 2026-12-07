"""API d'envoi de pistes musicales, fichiers ou archive, importées en tâche de fond."""

import logging
import shutil
from pathlib import Path
from typing import List

from fastapi import APIRouter, File, Form, UploadFile

from app.utils.executors import io_executor
from app.imports.import_jobs import create_job, run_import_job
from app.radio.importer import import_radio_tracks_from_files, import_radio_tracks_from_zip
from app.api.contract import AUDIO_UPLOAD_MAX_BYTES
from app.imports.staged_uploads import receive_multiple_uploads, receive_single_upload

from .schemas import ImportJobAccepted

logger = logging.getLogger(__name__)

router = APIRouter()


def _first_id(tracks) -> int | None:
    return tracks[0].id if tracks else None


def _run_files_import_job(job_id: str, tmp_dir: Path, temp_paths: list[str]) -> None:
    run_import_job(job_id, "Import radio", lambda: _first_id(import_radio_tracks_from_files(temp_paths, job_id=job_id)),
                   lambda: shutil.rmtree(tmp_dir, ignore_errors=True))


def _run_zip_import_job(job_id: str, temp_path: str) -> None:
    run_import_job(job_id, "Import radio ZIP", lambda: _first_id(import_radio_tracks_from_zip(temp_path, job_id=job_id)))


@router.post("/tracks/upload", response_model=ImportJobAccepted, status_code=202)
def upload_tracks(files: List[UploadFile] = File(...)):
    """Import multi-fichiers de morceaux (tous formats audio), traité en arrière-plan — voir GET /api/import-jobs."""
    tmp_dir, temp_paths = receive_multiple_uploads(files, "olmc_radio_upload_", AUDIO_UPLOAD_MAX_BYTES)

    label = Path(files[0].filename).name if files else "morceaux"
    job_id = create_job("radio", label, label)
    io_executor.submit(_run_files_import_job, job_id, tmp_dir, temp_paths)
    return {"job_id": job_id}


@router.post("/tracks/upload-zip", response_model=ImportJobAccepted, status_code=202)
def upload_tracks_zip(file: UploadFile | None = File(None), upload_id: str | None = Form(None)):
    """Import d'une archive ZIP de morceaux, traité en arrière-plan."""
    temp_path, filename = receive_single_upload(file, upload_id, forced_suffix=".zip")

    job_id = create_job("radio", filename or "archive.zip", filename)
    io_executor.submit(_run_zip_import_job, job_id, temp_path)
    return {"job_id": job_id}
