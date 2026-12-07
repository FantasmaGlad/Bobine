"""Opérations d'image par ImageDecoder et Bitmap d'Android, appelés depuis Python par Chaquopy."""
from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from . import still_images

logger = logging.getLogger(__name__)

MAX_PIXELS = 40_000_000
Source = Path | bytes
GRADIENT_TOP = (30, 34, 52)
GRADIENT_BOTTOM = (70, 74, 92)
LETTER_COLOR = (205, 210, 235)
LETTER_SIZE = 160


def sample_size(width: int, height: int, max_pixels: int = MAX_PIXELS) -> int:
    """Plus petit facteur de réduction (puissance de 2) qui ramène l'image sous la borne de pixels."""
    size = 1
    while (width // size) * (height // size) > max_pixels:
        size *= 2
    return size


def fitted_size(width: int, height: int, box: tuple[int, int]) -> tuple[int, int]:
    """Dimensions tenant dans `box`, proportions gardées, jamais agrandies."""
    scale = min(1.0, box[0] / width, box[1] / height)
    return max(1, round(width * scale)), max(1, round(height * scale))


def _bitmap(source: Source, box: tuple[int, int] | None):
    from java import dynamic_proxy, jclass

    image_decoder = jclass("android.graphics.ImageDecoder")

    class Header(dynamic_proxy(image_decoder.OnHeaderDecodedListener)):
        def onHeaderDecoded(self, decoder, info, _source):
            decoder.setAllocator(image_decoder.ALLOCATOR_SOFTWARE)
            size = info.getSize()
            width, height = size.getWidth(), size.getHeight()
            if box is None:
                decoder.setTargetSampleSize(sample_size(width, height))
            else:
                decoder.setTargetSize(*fitted_size(width, height, box))

    if isinstance(source, bytes):
        handle = image_decoder.createSource(jclass("java.nio.ByteBuffer").wrap(source))
    else:
        handle = image_decoder.createSource(jclass("java.io.File")(str(source)))
    return image_decoder.decodeBitmap(handle, Header())


def _decoded(source: Source, box: tuple[int, int] | None = None):
    try:
        return _bitmap(source, box)
    except Exception as android_error:
        return _decoded_by_ffmpeg(source, box, android_error)


def _decoded_by_ffmpeg(source: Source, box: tuple[int, int] | None, android_error: Exception):
    try:
        with still_images.as_png(source) as png:
            if png is None:
                raise ValueError(f"image illisible : {android_error}") from android_error
            try:
                return _bitmap(png, box)
            except Exception as exc:
                raise ValueError(f"image illisible : {exc}") from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.warning("Conversion ffmpeg d'une image impossible : %s", exc)
        raise ValueError(f"image illisible : {android_error}") from exc


def _encoded(bitmap, image_format: str, quality: int) -> bytes:
    from java import jclass

    stream = jclass("java.io.ByteArrayOutputStream")()
    try:
        if not bitmap.compress(getattr(jclass("android.graphics.Bitmap").CompressFormat, image_format), quality, stream):
            raise ValueError("Android n'a pas pu encoder l'image")
        return bytes(stream.toByteArray())
    finally:
        bitmap.recycle()


def verify(source: Source) -> None:
    _decoded(source, (64, 64)).recycle()


def fit_jpeg(source: Source, box: tuple[int, int], quality: int) -> bytes:
    return _encoded(_decoded(source, box), "JPEG", quality)


def fit_png(source: Source, box: tuple[int, int]) -> bytes:
    return _encoded(_decoded(source, box), "PNG", 100)


def to_web(source: Path, stem: Path) -> Path:
    dest = stem.with_suffix(".webp")
    dest.write_bytes(_encoded(_decoded(source), "WEBP_LOSSY", 92))
    return dest


def _color(rgb: tuple[int, int, int]):
    from java import jclass, jint

    return jint(jclass("android.graphics.Color").rgb(*rgb))


def placeholder_jpeg(letter: str, size: tuple[int, int]) -> bytes:
    from java import jclass

    width, height = size
    bitmap_class = jclass("android.graphics.Bitmap")
    paint_class = jclass("android.graphics.Paint")
    bitmap = bitmap_class.createBitmap(width, height, bitmap_class.Config.ARGB_8888)
    canvas = jclass("android.graphics.Canvas")(bitmap)
    background = paint_class()
    background.setShader(jclass("android.graphics.LinearGradient")(
        0.0, 0.0, 0.0, float(height), _color(GRADIENT_TOP), _color(GRADIENT_BOTTOM),
        jclass("android.graphics.Shader").TileMode.CLAMP))
    canvas.drawRect(0.0, 0.0, float(width), float(height), background)
    text = paint_class(paint_class.ANTI_ALIAS_FLAG)
    text.setColor(_color(LETTER_COLOR))
    text.setTextSize(float(LETTER_SIZE))
    bounds = jclass("android.graphics.Rect")()
    text.getTextBounds(letter, 0, len(letter), bounds)
    canvas.drawText(letter, (width - bounds.width()) / 2 - bounds.left, (height - bounds.height()) / 2 - bounds.top, text)
    return _encoded(bitmap, "JPEG", 88)


def decode(source: Path, dest: Path, extension: str) -> None:
    dest.write_bytes(_encoded(_decoded(source), "PNG", 100))
