from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Engine


def tables() -> tuple[str, ...]:
    from app.catalog.query import SOURCES

    return tuple(model.__tablename__ for model in SOURCES.values())


def name(table: str) -> str:
    return f"{table}_search"


def _statements(table: str) -> list[str]:
    index = name(table)
    remove = f"INSERT INTO {index}({index}, rowid, search_key) VALUES ('delete', old.id, old.search_key);"
    add = f"INSERT INTO {index}(rowid, search_key) VALUES (new.id, new.search_key);"
    return [
        f"CREATE VIRTUAL TABLE IF NOT EXISTS {index} USING fts5(search_key, content='{table}', content_rowid='id', tokenize='trigram')",
        f"CREATE TRIGGER IF NOT EXISTS {index}_insert AFTER INSERT ON {table} BEGIN {add} END",
        f"CREATE TRIGGER IF NOT EXISTS {index}_delete AFTER DELETE ON {table} BEGIN {remove} END",
        f"CREATE TRIGGER IF NOT EXISTS {index}_update AFTER UPDATE OF search_key ON {table} BEGIN {remove} {add} END",
        f"INSERT INTO {index}({index}) VALUES ('rebuild')",
    ]


def ensure(engine: Engine) -> None:
    """Creates the full-text index of every catalog table, its triggers, and rebuilds it from the table."""
    with engine.begin() as connection:
        for table in tables():
            for statement in _statements(table):
                connection.execute(text(statement))
