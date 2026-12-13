"""Hand-over of a received file to the import: a finished session, a direct upload or several files."""

import logging
import os
import shutil
import tempfile
from pathlib import Path
from typing import BinaryIO

from fastapi import HTTPException, UploadFile

from app.api.bounded_copy import copy_bounded
from app.api.contract import MEBIBYTE
from app.imports.staging import store
from app.imports.staging.session import get_session

logger = logging.getLogger(__name__)

RECEPTION_FAILED = "Réception du fichier impossible."


def take_staged_upload(upload_id: str, forced_suffix: str | None = None) -> tuple[str, str]:
    """Consume a finished session: return (file path, original name)."""
    session = get_session(upload_id)
    if not session.complete:
        logger.warning(
            "Upload %s: import requested while the transfer is incomplete (%d/%d bytes)",
            store.short_id(upload_id), session.offset, session.size,
        )
        raise HTTPException(
            status_code=409,
            detail=f"Téléversement incomplet ({session.offset}/{session.size} octets) — reprenez le transfert.",
        )
    suffix = forced_suffix or Path(session.filename).suffix.lower()
    final = store.staging_dir() / f"{upload_id}{suffix}"
    os.replace(store.part_path(upload_id), final)
    store.meta_path(upload_id).unlink(missing_ok=True)
    logger.info("Upload %s handed to the import: %d bytes", store.short_id(upload_id), session.size)
    return str(final), session.filename


def _copy_within_free_space(source: BinaryIO, target: BinaryIO, directory: Path) -> None:
    free = shutil.disk_usage(directory).free
    try:
        copy_bounded(source, target, int(free / store.FREE_SPACE_FACTOR))
    except HTTPException:
        logger.warning("Direct upload refused: not enough disk space (%d MB free in %s)", free // MEBIBYTE, directory)
        raise HTTPException(status_code=507, detail="Espace disque insuffisant sur le serveur.") from None


def receive_single_upload(file: UploadFile | None, upload_id: str | None, forced_suffix: str | None = None) -> tuple[str, str]:
    """Common entry point of the single-file import handlers."""
    if upload_id:
        return take_staged_upload(upload_id, forced_suffix)
    if file is None or not file.filename:
        raise HTTPException(status_code=422, detail="Aucun fichier reçu")
    suffix = forced_suffix or Path(file.filename).suffix.lower()
    temp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_path = temp_file.name
            _copy_within_free_space(file.file, temp_file, Path(temp_path).parent)
            return temp_path, file.filename
    except Exception as e:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except OSError:
                pass
        if isinstance(e, HTTPException):
            raise
        logger.error(f"Error receiving the upload: {e}", exc_info=True)
        raise HTTPException(status_code=422, detail=RECEPTION_FAILED)


def receive_multiple_uploads(files: list[UploadFile], prefix: str, limit: int) -> tuple[Path, list[str]]:
    """Common entry point of the multi-file import handlers: every file, under its bare name and bounded to `limit` bytes, in a temporary folder of its own."""
    tmp_dir = Path(tempfile.mkdtemp(prefix=prefix))
    temp_paths = []
    try:
        for f in files:
            dest = tmp_dir / Path(f.filename).name
            with open(dest, "wb") as out:
                copy_bounded(f.file, out, limit)
            temp_paths.append(str(dest))
    except Exception as e:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if isinstance(e, HTTPException):
            raise
        logger.error(f"Error receiving the multi-file upload: {e}", exc_info=True)
        raise HTTPException(status_code=422, detail=RECEPTION_FAILED)
    return tmp_dir, temp_paths
