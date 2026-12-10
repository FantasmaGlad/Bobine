"""System tray icon for the chosen update channel."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from pathlib import Path

from PIL import Image

from app import release_channel
from app.media.images.pillow import open_image

logger = logging.getLogger(__name__)

DEFAULT_ICON_FILENAME = "logo_bobine_icon.png"

TRAY_ICON_SIZE = 64


def channel_icon_filename(channel: str) -> str:
    return f"logo_bobine_icon_{channel}.png"


def detect_channel(
    fetch_settings: Callable[[], dict | None],
    hint_file: Path = release_channel.INSTALL_HINT_PATH,
) -> str:
    """Chosen channel: backend setting first."""
    try:
        settings = fetch_settings()
    except Exception as exc:
        logger.debug("Canal de mise à jour illisible via l'API : %s", exc)
        settings = None
    channel = release_channel.normalize((settings or {}).get("update_channel"))
    return channel or release_channel.install_channel(hint_file=hint_file)


def icon_candidates(channel: str, exe_dir: Path, images_dir: Path) -> list[Path]:
    """Locations tried in order: next to the executable first."""
    names = [channel_icon_filename(channel), DEFAULT_ICON_FILENAME]
    roots = [exe_dir, exe_dir.parent / "Resources", images_dir]
    return [root / name for root in roots for name in names]


def _square_thumbnail(path: Path, size: int) -> Image.Image:
    image = open_image(path).convert("RGBA")
    bbox = image.getbbox()
    cropped = image.crop(bbox) if bbox else image
    side = max(cropped.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(cropped, ((side - cropped.width) // 2, (side - cropped.height) // 2))
    return square.resize((size, size), Image.Resampling.LANCZOS)


def load_tray_image(channel: str, candidates: Iterable[Path], size: int = TRAY_ICON_SIZE) -> Image.Image:
    """First readable image among `candidates`, otherwise a plain square: the system tray always needs an icon, even in an incomplete installation."""
    for path in candidates:
        if not path.exists():
            continue
        try:
            return _square_thumbnail(path, size)
        except Exception as exc:
            logger.warning("Icône de barre système illisible (%s) : %s", path, exc)
    logger.warning("Aucune icône de barre système trouvée pour le canal %s : icône de repli", channel)
    return Image.new("RGBA", (size, size), (15, 110, 116, 255))
