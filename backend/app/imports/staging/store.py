"""Staging folder of the uploads: identifiers, file paths and free space."""

import re
import shutil
import tempfile
from pathlib import Path

from fastapi import HTTPException

ID_RE = re.compile(r"^[0-9a-f]{32}$")
FREE_SPACE_FACTOR = 1.1


def short_id(upload_id: str | None) -> str:
    """Short identifier for the logs (first 8 characters); a value that does not look like an identifier is never copied as is (client input)."""
    return upload_id[:8] if upload_id and ID_RE.fullmatch(upload_id) else "invalide"


def staging_dir() -> Path:
    path = Path(tempfile.gettempdir()) / "bobine-uploads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def validate_id(upload_id: str) -> str:
    if not ID_RE.fullmatch(upload_id or ""):
        raise HTTPException(status_code=404, detail="Téléversement introuvable")
    return upload_id


def part_path(upload_id: str) -> Path:
    return staging_dir() / f"{upload_id}.part"


def meta_path(upload_id: str) -> Path:
    return staging_dir() / f"{upload_id}.json"


def free_bytes() -> int:
    return shutil.disk_usage(staging_dir()).free
