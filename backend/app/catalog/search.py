from __future__ import annotations

from collections import defaultdict

from sqlalchemy.orm import Session

from app.catalog import query
from app.catalog.entries import Entry, LOADERS
from app.catalog.fold import words
from app.catalog.highlight import highlighted


def _entries(db: Session, keys: list[tuple[str, int]]) -> list[Entry]:
    ids: dict[str, list[int]] = defaultdict(list)
    for kind, ident in keys:
        ids[kind].append(ident)
    loaded = {(e.kind, e.id): e for kind, group in ids.items() for e in LOADERS[kind](db, group)}
    return [loaded[key] for key in keys if key in loaded]


def catalog(db: Session, kinds: tuple[str, ...], text: str | None, limit: int, offset: int) -> tuple[list[dict], int]:
    keys = [(row.kind, row.id) for row in db.execute(query.page(kinds, text, limit, offset))]
    found = words(text)
    entries = [entry.as_dict() for entry in _entries(db, keys)]
    return [{**entry, "highlight": highlighted(entry, found)} for entry in entries], db.execute(query.total(kinds, text)).scalar_one()


def kind_counts(db: Session, text: str | None) -> dict[str, int]:
    """Matches per media kind for a search, whatever kind the page is limited to."""
    found = {kind: count for kind, count in db.execute(query.counts(text))}
    return {kind: found.get(kind, 0) for kind in query.SOURCES}
