"""Opérations d'image de Bobine, faites par l'implémentation de la plateforme (`registry.py`)."""
from __future__ import annotations

from pathlib import Path

from .registry import platform_codec, platform_decoder

Source = Path | bytes


def verify(source: Source) -> None:
    """Vérifie qu'une image d'un format accepté se lit ; ValueError sinon."""
    platform_codec().verify(source)


def fit_jpeg(source: Source, box: tuple[int, int], quality: int) -> bytes:
    """JPEG réduit pour tenir dans `box`, proportions gardées ; ValueError si l'image ne se lit pas."""
    return platform_codec().fit_jpeg(source, box, quality)


def fit_png(source: Source, box: tuple[int, int]) -> bytes:
    """PNG avec transparence, réduit pour tenir dans `box` ; ValueError si l'image ne se lit pas."""
    return platform_codec().fit_png(source, box)


def to_web(source: Path, stem: Path) -> Path:
    """Copie lisible par tous les navigateurs à côté de `stem`, extension choisie par la plateforme."""
    return platform_codec().to_web(source, stem)


def placeholder_jpeg(letter: str, size: tuple[int, int]) -> bytes:
    """Miniature de secours : dégradé sobre et initiale centrée."""
    return platform_codec().placeholder_jpeg(letter, size)


def decode_to_png(source: Path, original_filename: str) -> Path:
    """Décode `source` en PNG à côté de lui avec le décodeur de la plateforme ; lève ValueError si impossible."""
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
