from __future__ import annotations

from sqlalchemy import Float, String, cast, column, func, literal, literal_column, select, table, union_all

from app.catalog import index
from app.catalog.fold import words as query_words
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

TRIGRAM = 3


def indexed(word: str) -> bool:
    return len(word) >= TRIGRAM and not word.isdigit()


def phrase(words: list[str]) -> str:
    return " AND ".join('"' + word.replace('"', '""') + '"' for word in words)


def _source(rank: int, kind: str, words: list[str]):
    model = SOURCES[kind]
    haystack = func.coalesce(model.search_key, "") + " " + cast(model.id, String)
    long_words = [word for word in words if indexed(word)]
    score = literal(0.0, Float)
    statement = select(literal(rank).label("rank"), literal(kind).label("kind"), model.id.label("id"), model.sort_key.label("sort"))
    if long_words:
        name = index.name(model.__tablename__)
        search = table(name, column("rowid"), column("rank"))
        score = search.c.rank
        statement = statement.join(search, search.c.rowid == model.id).where(literal_column(name).op("MATCH")(phrase(long_words)))
    statement = statement.add_columns(score.label("score"))
    return statement.where(*(func.instr(haystack, word) > 0 for word in words if not indexed(word)))


def matching(kinds: tuple[str, ...], query: str | None):
    words = query_words(query)
    return union_all(*(_source(rank, kind, words) for rank, kind in enumerate(kinds))).subquery()


def ids(kind: str, query: str | None):
    return select(matching((kind,), query).c.id)


def page(kinds: tuple[str, ...], query: str | None, limit: int, offset: int):
    rows = matching(kinds, query)
    return select(rows.c.kind, rows.c.id).order_by(rows.c.score, rows.c.rank, rows.c.sort, rows.c.id).limit(limit).offset(offset)


def total(kinds: tuple[str, ...], query: str | None):
    return select(func.count()).select_from(matching(kinds, query))


def counts(query: str | None):
    rows = matching(tuple(SOURCES), query)
    return select(rows.c.kind, func.count()).group_by(rows.c.kind)
