"""Ouverture Pillow bornée aux formats que Bobine accepte : aucun autre décodeur n'est essayé."""
from __future__ import annotations

from functools import cache
from typing import IO

from app.utils import media_formats


@cache
def accepted_formats() -> tuple[str, ...]:
    from PIL import Image

    Image.init()
    registered = Image.registered_extensions()
    return tuple(sorted({registered[ext] for ext in media_formats.BACKGROUND_IMAGE_SOURCES if ext in registered}))


def open_image(source: str | bytes | IO[bytes]):
    from PIL import Image

    return Image.open(source, formats=accepted_formats())
