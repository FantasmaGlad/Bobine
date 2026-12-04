"""Opérations d'image par Pillow, ouverture bornée aux formats que Bobine accepte."""
from __future__ import annotations

import io
from contextlib import contextmanager
from functools import cache
from pathlib import Path
from typing import IO, Iterator

from app.utils import media_formats

Source = Path | bytes


@cache
def accepted_formats() -> tuple[str, ...]:
    from PIL import Image

    Image.init()
    registered = Image.registered_extensions()
    return tuple(sorted({registered[ext] for ext in media_formats.BACKGROUND_IMAGE_SOURCES if ext in registered}))


def open_image(source: str | Path | IO[bytes]):
    from PIL import Image

    return Image.open(source, formats=accepted_formats())


@contextmanager
def _opened(source: Source) -> Iterator:
    from PIL import Image, UnidentifiedImageError

    try:
        with open_image(io.BytesIO(source) if isinstance(source, bytes) else source) as image:
            yield image
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError(str(exc)) from exc


def verify(source: Source) -> None:
    with _opened(source) as image:
        image.verify()


def _fit(source: Source, box: tuple[int, int], mode: str, image_format: str, **options) -> bytes:
    from PIL import Image

    with _opened(source) as image:
        image = image.convert(mode)
        image.thumbnail(box, Image.Resampling.LANCZOS)
        output = io.BytesIO()
        image.save(output, image_format, **options)
    return output.getvalue()


def fit_jpeg(source: Source, box: tuple[int, int], quality: int) -> bytes:
    return _fit(source, box, "RGB", "JPEG", quality=quality, optimize=True)


def fit_png(source: Source, box: tuple[int, int]) -> bytes:
    return _fit(source, box, "RGBA", "PNG")


def web_image_format() -> tuple[str, str]:
    """WebP quand Pillow sait l'écrire, sinon PNG (APNG pour une animation), lu par tous les navigateurs."""
    from PIL import Image

    Image.init()
    return ("WEBP", ".webp") if "WEBP" in Image.SAVE else ("PNG", ".png")


def _flat(img):
    if img.mode.startswith("I;16") or img.mode in ("I", "F"):
        return img.convert("I").point(lambda value: value * (1 / 256)).convert("L")
    alpha = "A" in img.getbands() or "transparency" in img.info
    return img.convert("RGBA" if alpha else "RGB")


def _save_web(img, dest: Path, image_format: str) -> None:
    animated = getattr(img, "n_frames", 1) > 1
    if image_format == "WEBP":
        if animated:
            img.save(dest, "WEBP", save_all=True, quality=90, method=4, loop=img.info.get("loop", 0))
        else:
            _flat(img).save(dest, "WEBP", quality=92, method=4)
    elif animated:
        img.save(dest, "PNG", save_all=True, loop=img.info.get("loop", 0))
    else:
        _flat(img).save(dest, "PNG", optimize=True)


def to_web(source: Path, stem: Path) -> Path:
    image_format, suffix = web_image_format()
    dest = stem.with_suffix(suffix)
    try:
        with _opened(source) as image:
            _save_web(image, dest, image_format)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return dest


def placeholder_jpeg(letter: str, size: tuple[int, int]) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    width, height = size
    image = Image.new("RGB", (width, height), (30, 34, 48))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        shade = int(30 + 40 * y / height)
        draw.line([(0, y), (width, y)], fill=(shade, shade + 4, shade + 22))
    try:
        font = ImageFont.load_default(size=160)
    except TypeError:
        font = ImageFont.load_default()
    box = draw.textbbox((0, 0), letter, font=font)
    draw.text(((width - (box[2] - box[0])) / 2 - box[0], (height - (box[3] - box[1])) / 2 - box[1]), letter,
              fill=(205, 210, 235), font=font)
    output = io.BytesIO()
    image.save(output, "JPEG", quality=88)
    return output.getvalue()
