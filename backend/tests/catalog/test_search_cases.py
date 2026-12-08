import json
import os
from pathlib import Path

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

import pytest

from app.catalog import query
from app.catalog.fold import words
from app.catalog.highlight import segments
from app.database import SessionLocal, init_db
from app.models import ImportSource, Video

CASES = json.loads((Path(__file__).resolve().parents[3] / "frontend" / "tests" / "search-cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("text", "expected"), CASES["words"])
def test_query_words_follow_the_shared_cases(text, expected):
    assert words(text) == expected


@pytest.mark.parametrize(("text", "typed", "expected"), CASES["highlight"])
def test_highlight_runs_follow_the_shared_cases(text, typed, expected):
    assert segments(text, words(typed)) == expected


def test_the_search_engine_matches_the_shared_cases():
    init_db()
    with SessionLocal() as db:
        rows = [Video(file_path=f"data/test_videos/case_{n}.mp4", title=text, duration_seconds=60.0, source=ImportSource.upload)
                for n, (text, _, _) in enumerate(CASES["match"])]
        db.add_all(rows)
        db.commit()
        try:
            for row, (text, typed, expected) in zip(rows, CASES["match"]):
                found = set(db.scalars(query.ids("video", typed)))
                assert (row.id in found) == expected, (text, typed)
        finally:
            db.query(Video).filter(Video.id.in_([row.id for row in rows])).delete(synchronize_session=False)
            db.commit()
