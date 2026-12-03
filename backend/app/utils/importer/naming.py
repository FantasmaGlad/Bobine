"""Titre, programme et version proposés à partir du nom d'un fichier ou d'un dossier de cours."""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

_JS_SPACES = "\t\n\v\f\r \u00a0\u1680" + "".join(chr(c) for c in range(0x2000, 0x200B)) + "\u2028\u2029\u202f\u205f\u3000\ufeff"
_ARCHIVE_SUFFIX = re.compile(r"\.tar\.(?:gz|xz|bz2)\Z", re.IGNORECASE | re.ASCII)
_EXTENSION = re.compile(r"\.[a-z0-9]{2,5}\Z", re.IGNORECASE | re.ASCII)
_SEPARATORS = re.compile(r"[_.]+")
_CANDIDATE = re.compile(rf"([A-Za-zÀ-ÖØ-öø-ÿ]+)[{re.escape(_JS_SPACES)}-]+([0-9]{{1,4}})(?![A-Za-z0-9_])")
_RESOLUTIONS = frozenset({"144", "240", "360", "480", "720", "1080", "1440", "2160", "4320"})


@dataclass(frozen=True)
class MediaName:
    title: str
    program: str
    release: str


def _skipped(word: str, number: str, known: list[str]) -> bool:
    is_year = len(number) == 4 and 1900 <= int(number) <= 2099
    is_known = any(p.lower() == word.lower() for p in known)
    return (is_year or number in _RESOLUTIONS) and not is_known


def parse_media_name(raw_name: str, known_programs: Iterable[str] = ()) -> MediaName:
    """« Programme Numéro » tiré du nom ; programme écrit comme dans la bibliothèque s'il y est déjà."""
    known = [p for p in known_programs if p]
    stem = _EXTENSION.sub("", _ARCHIVE_SUFFIX.sub("", raw_name, count=1), count=1)
    cleaned = _SEPARATORS.sub(" ", stem).strip(_JS_SPACES)
    for match in _CANDIDATE.finditer(cleaned):
        word, number = match.groups()
        if _skipped(word, number, known):
            continue
        program = next((p for p in known if p.lower() == word.lower()), word[0].upper() + word[1:].lower())
        return MediaName(f"{program} {number}", program, number)
    in_name = next((p for p in known if p.lower() in cleaned.lower()), "")
    return MediaName(cleaned, in_name, "")
