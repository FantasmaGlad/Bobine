"""Reconciliation at startup of the media files and the database."""
import logging
from pathlib import Path
from app.config import settings
from app.database import SessionLocal
from app.models import Video


logger = logging.getLogger(__name__)


def reconcile_orphaned_media() -> None:
    """Safety net at startup for the files an abrupt stop left between their move to the final folder and the database commit."""
    from app.media_assets.registry import COLLECTIONS

    db = SessionLocal()
    try:
        folders = [(Path(settings.media_dir), {row[0] for row in db.query(Video.file_path).all()})]
        folders += [(Path(c.directory()), {row[0] for row in db.query(c.model.file_path).all()}) for c in COLLECTIONS]
    finally:
        db.close()

    for directory, known_paths in folders:
        if not directory.is_dir():
            continue
        for entry in directory.iterdir():
            if not entry.is_file():
                continue
            if entry.name.startswith("temp_"):
                try:
                    entry.unlink()
                    logger.warning(f"Fichier temporaire orphelin nettoyé au démarrage : {entry}")
                except OSError as e:
                    logger.error(f"Impossible de nettoyer le fichier temporaire orphelin {entry}: {e}")
                continue
            if str(entry) not in known_paths:
                logger.warning(
                    f"Fichier orphelin détecté (aucune ligne en base ne le référence) : {entry} — "
                    "probablement laissé par un arrêt brutal du service pendant un import. "
                    "À vérifier/nettoyer manuellement."
                )
