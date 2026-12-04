"""Décodage d'une image fixe par ffmpeg (ordinateurs) ; HEIC exige ffmpeg 7.1 ou plus récent."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from app.utils.ffmpeg_binaries import FFMPEG_BIN, run_ffmpeg
from app.utils.video_utils.limits import FFMPEG_THUMBNAIL_TIMEOUT_SECONDS

HEIF = frozenset({".heic", ".heif"})


def supports_heif(version_line: str) -> bool:
    """Grilles HEIF lues depuis ffmpeg 7.1 ; une version de développement (N-…) est récente."""
    match = re.search(r"ffmpeg version (\S+)", version_line)
    if not match:
        return False
    version = match.group(1)
    if version.startswith(("N-", "git-")):
        return True
    numbers = re.match(r"n?(\d+)\.(\d+)", version)
    return bool(numbers) and (int(numbers.group(1)), int(numbers.group(2))) >= (7, 1)


@lru_cache(maxsize=1)
def _version_line() -> str:
    result = run_ffmpeg([FFMPEG_BIN, "-hide_banner", "-version"], FFMPEG_THUMBNAIL_TIMEOUT_SECONDS)
    return (result.stdout or "").splitlines()[0] if result.stdout else ""


def decode(source: Path, dest: Path, extension: str) -> None:
    if extension in HEIF and not supports_heif(_version_line()):
        raise ValueError("les images HEIC demandent ffmpeg 7.1 ou plus récent sur cet ordinateur")
    cmd = [FFMPEG_BIN, "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), "-frames:v", "1", "-c:v", "png", str(dest)]
    result = run_ffmpeg(cmd, FFMPEG_THUMBNAIL_TIMEOUT_SECONDS)
    if result.returncode != 0:
        raise ValueError(f"ffmpeg ne lit pas cette image : {(result.stderr or '').strip()[-300:]}")
