import logging
import shutil
from pathlib import Path
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)


def get_storage_usage() -> dict[str, Any]:
    """Espace disque du volume qui porte le dossier des médias."""
    probe = Path(settings.media_dir)
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent

    try:
        usage = shutil.disk_usage(probe)
        used_pct = round((usage.used / usage.total) * 100, 1) if usage.total else 0.0
        return {
            "total_bytes": usage.total,
            "used_bytes": usage.used,
            "free_bytes": usage.free,
            "used_percent": used_pct,
        }
    except Exception as exc:
        logger.warning("Espace disque illisible : %s", exc)
        return {"total_bytes": 0, "used_bytes": 0, "free_bytes": 0, "used_percent": 0.0}
