from __future__ import annotations

from functools import lru_cache

from sqlalchemy import Float, String, bindparam, cast, column, func, literal, literal_column, select, table, union_all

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


def _split(query: str | None) -> tuple[list[str], list[str]]:
    words = query_words(query)
    return [word for word in words if indexed(word)], [word for word in words if not indexed(word)]


def _source(rank: int, kind: str, match, exact: list):
    model = SOURCES[kind]
    haystack = func.coalesce(model.search_key, "") + " " + cast(model.id, String)
    score = literal(0.0, Float)
    statement = select(literal(rank).label("rank"), literal(kind).label("kind"), model.id.label("id"), model.sort_key.label("sort"))
    if match is not None:
        name = index.name(model.__tablename__)
        search = table(name, column("rowid"), column("rank"))
        score = search.c.rank
        statement = statement.join(search, search.c.rowid == model.id).where(literal_column(name).op("MATCH")(match))
    statement = statement.add_columns(score.label("score"))
    return statement.where(*(func.instr(haystack, word) > 0 for word in exact))


def _matching(kinds: tuple[str, ...], match, exact: list):
    return union_all(*(_source(rank, kind, match, exact) for rank, kind in enumerate(kinds))).subquery()


def _bound(kinds: tuple[str, ...], ranked: bool, exact: int):
    return _matching(kinds, bindparam("phrase") if ranked else None, [bindparam(f"word_{at}") for at in range(exact)])


def _values(ranked: list[str], exact: list[str]) -> dict:
    values = {f"word_{at}": word for at, word in enumerate(exact)}
    return {**values, "phrase": phrase(ranked)} if ranked else values


def ids(kind: str, query: str | None):
    ranked, exact = _split(query)
    return select(_matching((kind,), phrase(ranked) if ranked else None, exact).c.id)


@lru_cache(maxsize=64)
def _page(kinds: tuple[str, ...], ranked: bool, exact: int):
    rows = _bound(kinds, ranked, exact)
    return select(rows.c.kind, rows.c.id).order_by(rows.c.score, rows.c.rank, rows.c.sort, rows.c.id).limit(bindparam("limit")).offset(bindparam("offset"))


@lru_cache(maxsize=16)
def _counts(ranked: bool, exact: int):
    rows = _bound(tuple(SOURCES), ranked, exact)
    return select(rows.c.kind, func.count()).group_by(rows.c.kind)


def page(kinds: tuple[str, ...], query: str | None, limit: int, offset: int) -> tuple:
    """Statement built once per shape of search, and the values of this search."""
    ranked, exact = _split(query)
    return _page(kinds, bool(ranked), len(exact)), {**_values(ranked, exact), "limit": limit, "offset": offset}


def counts(query: str | None) -> tuple:
    ranked, exact = _split(query)
    return _counts(bool(ranked), len(exact)), _values(ranked, exact)
