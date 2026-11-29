from __future__ import annotations

from sqlalchemy import String, cast, func, literal, select, union_all

from app.catalog.fold import fold
from app.models import AudioCourse, AudioPlaylist, Background, Playlist, RadioPlaylist, RadioTrack, Video

SOURCES = {
    "video": Video,
    "playlist": Playlist,
    "audio": AudioCourse,
    "audio-playlist": AudioPlaylist,
    "background": Background,
    "radio-track": RadioTrack,
    "radio-playlist": RadioPlaylist,
}


def _source(rank: int, kind: str, words: list[str]):
    model = SOURCES[kind]
    haystack = func.coalesce(model.search_key, "") + " " + cast(model.id, String)
    statement = select(literal(rank).label("rank"), literal(kind).label("kind"), model.id.label("id"), model.sort_key.label("sort"))
    return statement.where(*(func.instr(haystack, word) > 0 for word in words))


def matching(kinds: tuple[str, ...], query: str | None):
    words = fold(query).split()
    return union_all(*(_source(rank, kind, words) for rank, kind in enumerate(kinds))).subquery()


def page(kinds: tuple[str, ...], query: str | None, limit: int, offset: int):
    rows = matching(kinds, query)
    return select(rows.c.kind, rows.c.id).order_by(rows.c.rank, rows.c.sort, rows.c.id).limit(limit).offset(offset)


def total(kinds: tuple[str, ...], query: str | None):
    return select(func.count()).select_from(matching(kinds, query))
