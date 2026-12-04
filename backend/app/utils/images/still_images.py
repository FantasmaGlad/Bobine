"""Images fixes qu'Android ne lit pas (TIFF, TGA, PCX, PNM, QOI, SGI, DDS, JPEG 2000) converties en PNG par ffmpeg."""
from __future__ import annotations

import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.utils.ffmpeg_binaries import FFMPEG_BIN, FFPROBE_BIN, run_ffmpeg, run_ffprobe
from app.utils.video_utils.limits import FFMPEG_THUMBNAIL_TIMEOUT_SECONDS

IMAGE_DEMUXERS = frozenset({
    "bmp_pipe", "dds_pipe", "ico", "j2k_pipe", "pam_pipe", "pbm_pipe", "pcx_pipe", "pgm_pipe", "ppm_pipe",
    "qoi_pipe", "sgi_pipe", "tiff_pipe",
})
EXTENSION_ONLY = frozenset({".tga"})


def demuxer(path: Path) -> str | None:
    """Démultiplexeur d'image reconnu au contenu, ou par l'extension pour TGA qui n'a pas de signature."""
    if path.suffix.lower() in EXTENSION_ONLY:
        return "image2"
    result = run_ffprobe([FFPROBE_BIN, "-v", "error", "-show_entries", "format=format_name", "-of", "csv=p=0", str(path)],
                         FFMPEG_THUMBNAIL_TIMEOUT_SECONDS)
    name = (result.stdout or "").strip() if result.returncode == 0 else ""
    return name if name in IMAGE_DEMUXERS else None


def _temporary(suffix: str, content: bytes | None = None) -> Path:
    handle, name = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(handle, "wb") as stream:
        if content:
            stream.write(content)
    return Path(name)


@contextmanager
def as_png(source: Path | bytes) -> Iterator[Path | None]:
    """PNG temporaire tiré d'une image fixe reconnue, None pour tout autre contenu ; supprimé à la sortie."""
    created = []
    try:
        path = source if isinstance(source, Path) else _temporary(".bin", source)
        if path is not source:
            created.append(path)
        name = demuxer(path)
        if name is None:
            yield None
            return
        dest = _temporary(".png")
        created.append(dest)
        cmd = [FFMPEG_BIN, "-hide_banner", "-loglevel", "error", "-y", "-f", name, "-i", str(path),
               "-frames:v", "1", "-c:v", "png", str(dest)]
        result = run_ffmpeg(cmd, FFMPEG_THUMBNAIL_TIMEOUT_SECONDS)
        if result.returncode != 0 or dest.stat().st_size == 0:
            raise ValueError(f"ffmpeg ne lit pas cette image : {(result.stderr or '').strip()[-300:]}")
        yield dest
    finally:
        for path in created:
            path.unlink(missing_ok=True)
