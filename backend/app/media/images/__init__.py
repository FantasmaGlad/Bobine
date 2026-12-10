"""Image operations of Bobine, done by the implementation of the platform (`registry.py`)."""
from __future__ import annotations

from pathlib import Path

from .registry import platform_codec, platform_decoder

Source = Path | bytes


def verify(source: Source) -> None:
    """Check that an image of an accepted format can be read; ValueError otherwise."""
    platform_codec().verify(source)


def fit_jpeg(source: Source, box: tuple[int, int], quality: int) -> bytes:
    """JPEG reduced to fit in `box`, proportions kept; ValueError when the image cannot be read."""
    return platform_codec().fit_jpeg(source, box, quality)


def fit_png(source: Source, box: tuple[int, int]) -> bytes:
    """PNG with transparency, reduced to fit in `box`; ValueError when the image cannot be read."""
    return platform_codec().fit_png(source, box)


def to_web(source: Path, stem: Path) -> Path:
    """Copy readable by every browser next to `stem`, extension chosen by the platform."""
    return platform_codec().to_web(source, stem)


def placeholder_jpeg(letter: str, size: tuple[int, int]) -> bytes:
    """Fallback thumbnail: plain gradient and centred initial."""
    return platform_codec().placeholder_jpeg(letter, size)


def decode_to_png(source: Path, original_filename: str) -> Path:
    """Decode `source` to a PNG next to it with the decoder of the platform; raise ValueError when impossible."""
    dest = source.with_name(f"{source.name}.decoded.png")
    try:
        platform_decoder()(source, dest, Path(original_filename).suffix.lower())
    except ValueError:
        dest.unlink(missing_ok=True)
        raise
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise ValueError(f"décodage impossible sur cet appareil : {exc}") from exc
    if not dest.exists() or dest.stat().st_size == 0:
        dest.unlink(missing_ok=True)
        raise ValueError("le décodeur n'a produit aucune image")
    return dest
