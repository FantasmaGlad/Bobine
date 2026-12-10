from typing import BinaryIO

from fastapi import HTTPException

from app.api.contract import MEBIBYTE


def copy_bounded(source: BinaryIO, target: BinaryIO, limit: int) -> int:
    """Copy `source` to `target` and answer 413 as soon as the upload exceeds `limit` bytes."""
    copied = 0
    while chunk := source.read(min(MEBIBYTE, limit - copied + 1)):
        copied += len(chunk)
        if copied > limit:
            raise HTTPException(status_code=413, detail=f"Fichier trop volumineux ({limit // MEBIBYTE} Mo maximum).")
        target.write(chunk)
    return copied
