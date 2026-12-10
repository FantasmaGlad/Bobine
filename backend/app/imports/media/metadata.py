"""Métadonnées d'un média importé, avec repli quand ffprobe échoue."""
import logging
from pathlib import Path
from app.media.probe.probe import UnreadableMediaError, extract_metadata
from app.media.probe.container import read_mp4_duration_seconds


logger = logging.getLogger(__name__)


def extract_metadata_or_unknown(file_path: str, original_filename: str) -> dict:
    """Métadonnées du fichier, inconnues quand ffprobe ne peut pas tourner ; un fichier que ffprobe refuse est rejeté."""
    try:
        return extract_metadata(file_path)
    except UnreadableMediaError as e:
        raise UnreadableMediaError(f"Le fichier {original_filename} n'est pas un média lisible.") from e
    except Exception as e:
        logger.error(
            f"ffprobe unavailable or failed for {original_filename}: import "
            f"continues without metadata (duration, resolution and codec unknown, "
            f"DRM detection impossible): {e}"
        )
        duration = None
        if Path(file_path).suffix.lower() in (".mp4", ".m4v"):
            duration = read_mp4_duration_seconds(file_path)
        return {
            "duration_seconds": duration,
            "width": None,
            "height": None,
            "codec": None,
            "audio_codec": None,
            "audio_channels": None,
            "fps": None,
            "bitrate_kbps": None,
            "pix_fmt": None,
            "description": None,
            "is_drm": False,
        }
