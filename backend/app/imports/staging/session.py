"""Upload session: metadata on disk, offset of the received part, creation and resumption."""

import json
import logging
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException

from app.imports.staging import store
from app.imports.staging.cleanup import purge_stale

logger = logging.getLogger(__name__)

CHUNK_SIZE = 8 * 1024 * 1024


@dataclass
class Session:
    upload_id: str
    filename: str
    size: int
    fingerprint: str | None
    created_at: float

    @property
    def offset(self) -> int:
        try:
            return store.part_path(self.upload_id).stat().st_size
        except OSError:
            return 0

    @property
    def complete(self) -> bool:
        return self.offset == self.size


def get_session(upload_id: str) -> Session:
    store.validate_id(upload_id)
    try:
        meta = json.loads(store.meta_path(upload_id).read_text(encoding="utf-8"))
        return Session(upload_id, meta["filename"], int(meta["size"]), meta.get("fingerprint"), float(meta["created_at"]))
    except (OSError, ValueError, KeyError):
        logger.warning("Upload %s: session not found or expired", store.short_id(upload_id))
        raise HTTPException(status_code=404, detail="Téléversement introuvable ou expiré")


def create_session(filename: str, size: int, fingerprint: str | None) -> Session:
    if size < 0:
        raise HTTPException(status_code=422, detail="Taille de fichier invalide")
    purge_stale()
    if fingerprint:
        for meta_file in store.staging_dir().glob("*.json"):
            try:
                existing = get_session(meta_file.stem)
            except HTTPException:
                continue
            if existing.fingerprint == fingerprint and existing.size == size and not existing.complete:
                logger.info(
                    "Upload %s resumed: %d/%d bytes already received (same file selected again)",
                    store.short_id(existing.upload_id), existing.offset, size,
                )
                return existing
    free = store.free_bytes()
    if size * store.FREE_SPACE_FACTOR > free:
        logger.warning(
            "Upload refused: not enough disk space (%d MB free in %s, %d MB announced)",
            free // 1_048_576, store.staging_dir(), size // 1_048_576,
        )
        raise HTTPException(
            status_code=507,
            detail=f"Espace disque insuffisant sur le serveur ({free // 1_048_576} Mo libres, {size // 1_048_576} Mo requis).",
        )
    upload_id = uuid.uuid4().hex
    session = Session(upload_id, Path(filename).name or "fichier", size, fingerprint, time.time())
    store.meta_path(upload_id).write_text(
        json.dumps({
            "filename": session.filename, "size": size,
            "fingerprint": fingerprint, "created_at": session.created_at,
        }),
        encoding="utf-8",
    )
    store.part_path(upload_id).touch()
    logger.info(
        "Upload %s created: %d bytes, extension %s, directory %s",
        store.short_id(upload_id), size, Path(session.filename).suffix.lower() or "(aucune)", store.staging_dir(),
    )
    return session
