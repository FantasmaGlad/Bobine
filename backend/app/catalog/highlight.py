from __future__ import annotations

from functools import lru_cache
from itertools import groupby

from app.catalog.fold import fold


@lru_cache(maxsize=4096)
def _fold_char(char: str) -> str:
    return fold(char)


def _positions(text: str) -> tuple[str, list[int], list[int]]:
    pieces = [_fold_char(char) for char in text]
    folded = "".join(pieces)
    if len(folded) == len(text) and all(pieces):
        same = list(range(len(text)))
        return folded, same, same
    origin, owner = [], []
    for at, piece in enumerate(pieces):
        origin.extend([at] * len(piece))
        owner.append(at if piece or not owner else owner[-1])
    return folded, origin, owner


def _marked(text: str, found: list[str]) -> list[bool]:
    folded, origin, owner = _positions(text)
    marked = [False] * len(text)
    for word in found:
        start = folded.find(word)
        while start >= 0:
            for k in range(start, start + len(word)):
                marked[origin[k]] = True
            start = folded.find(word, start + len(word))
    return [marked[base] for base in owner]


def segments(text: str | None, found: list[str]) -> list[dict]:
    """Splits a text into matched and unmatched runs for the folded query words."""
    if text is None:
        return []
    if not text or not any(word in fold(text) for word in found):
        return [{"text": text, "match": False}]
    runs, at = [], 0
    for match, group in groupby(_marked(text, found)):
        size = len(list(group))
        runs.append({"text": text[at:at + size], "match": match})
        at += size
    return runs


def highlighted(entry: dict, found: list[str]) -> dict | None:
    if not found:
        return None
    return {"title": segments(entry["title"], found), "subtitle": segments(entry["subtitle"], found)}
