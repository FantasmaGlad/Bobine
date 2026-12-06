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


def kind_counts(db: Session, text: str | None) -> dict[str, int]:
    """Matches per media kind for a search, whatever kind the page is limited to."""
    found = {kind: count for kind, count in db.execute(*query.counts(text))}
    return {kind: found.get(kind, 0) for kind in query.SOURCES}


def catalog(db: Session, kind: str | None, text: str | None, limit: int, offset: int) -> dict:
    """One page of matches, the matches per kind, and their total for the kind asked or for all of them."""
    kinds = kind_counts(db, text)
    keys = [(row.kind, row.id) for row in db.execute(*query.page((kind,) if kind else tuple(query.SOURCES), text, limit, offset))]
    found = words(text)
    items = [{**entry, "highlight": highlighted(entry, found)} for entry in (entry.as_dict() for entry in _entries(db, keys))]
    return {"items": items, "total": kinds[kind] if kind else sum(kinds.values()), "kinds": kinds}
