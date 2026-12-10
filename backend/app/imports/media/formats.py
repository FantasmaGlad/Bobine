from pathlib import Path
from app.media import media_formats


SUPPORTED_EXTENSIONS = media_formats.VIDEO


IMAGE_EXTENSIONS = media_formats.BACKGROUND_IMAGE_SOURCES


BACKGROUND_SUPPORTED_EXTENSIONS = media_formats.BACKGROUND_VIDEO | IMAGE_EXTENSIONS


def is_image_background(file_path: str) -> bool:
    """Still or animated image background, recognized by the extension of the stored file (converted formats are stored as WebP)."""
    return Path(file_path).suffix.lower() in media_formats.BACKGROUND_IMAGE
