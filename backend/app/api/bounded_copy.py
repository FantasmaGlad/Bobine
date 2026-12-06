"""Copie d'un envoi vers un fichier, interrompue au-delà d'un plafond d'octets."""
from typing import BinaryIO

from fastapi import HTTPException

from app.api.contract import MEBIBYTE


def copy_bounded(source: BinaryIO, target: BinaryIO, limit: int) -> int:
    """Copie `source` dans `target` et répond 413 dès que l'envoi dépasse `limit` octets."""
    copied = 0
    while chunk := source.read(min(MEBIBYTE, limit - copied + 1)):
        copied += len(chunk)
        if copied > limit:
            raise HTTPException(status_code=413, detail=f"Fichier trop volumineux ({limit // MEBIBYTE} Mo maximum).")
        target.write(chunk)
    return copied
