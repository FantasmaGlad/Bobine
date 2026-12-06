import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

import json
from typing import List, Optional

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
from pydantic import VERSION, BaseModel
from sqlalchemy.orm import selectinload

from app.api import encoded as encoded_module
from app.api.encoded import encoded, encoder
from app.api.responses import OutputState
from app.api.routes.catalog import MediaPage
from app.api.routes.outputs import _snapshot
from app.api.routes.radio.schemas import RadioTrackResponse, track_response
from app.api.routes.videos.schemas import VideoResponse
from app.catalog.search import catalog, kind_counts
from app.database import SessionLocal, init_db
from app.main import app
from app.models import ImportSource, RadioTag, RadioTrack, Video
from app.outputs import OUTPUTS


def _reference(model, content):
    if VERSION.startswith("1."):
        from pydantic import parse_obj_as

        return jsonable_encoder(parse_obj_as(List[model], content))
    from pydantic import TypeAdapter

    adapter = TypeAdapter(List[model])
    return adapter.dump_python(adapter.validate_python(content, from_attributes=True), mode="json")


def _same_as_pydantic(model, content):
    assert json.loads(encoded(model, content).body) == json.loads(json.dumps(_reference(model, content)))
    encode = encoder(model)
    assert json.loads(json.dumps([encode(item) for item in content])) == json.loads(json.dumps(_reference(model, content)))


@pytest.fixture()
def library():
    init_db()
    with SessionLocal() as db:
        tag = RadioTag(name="Énergie")
        rows = [
            Video(file_path="data/test_videos/encoded_a.mp4", source=ImportSource.upload, title="Échauffement", program="Pilates",
                  duration_seconds=60, width=4096, height=2160, fps=60, codec="hevc", pix_fmt="yuv420p10le"),
            Video(file_path="data/test_videos/encoded_b.mp4", source=ImportSource.watched_folder, title="Sans durée"),
            RadioTrack(file_path="data/test_radio/encoded_a.mp3", source=ImportSource.upload, title="Zoé", year=2024, duration_seconds=180,
                       tags=[tag]),
            RadioTrack(file_path="data/test_radio/encoded_b.mp3", source=ImportSource.upload, title="Inconnue"),
        ]
        db.add_all(rows)
        db.commit()
        ids = [(type(row), row.id) for row in rows] + [(RadioTag, tag.id)]
    yield
    with SessionLocal() as db:
        for model, ident in ids:
            db.query(model).filter(model.id == ident).delete(synchronize_session=False)
        db.commit()


def test_heavy_responses_match_the_pydantic_output(library):
    with SessionLocal() as db:
        _same_as_pydantic(VideoResponse, db.query(Video).all())
        tracks = db.query(RadioTrack).options(selectinload(RadioTrack.tags)).all()
        _same_as_pydantic(RadioTrackResponse, [track_response(track) for track in tracks])
        _same_as_pydantic(OutputState, [_snapshot(output, "kiosk") for output in OUTPUTS])
        for text in (None, "echauf zoe"):
            entries, total = catalog(db, ("video", "radio-track"), text, 100, 0)
            page = {"items": entries, "total": total, "kinds": kind_counts(db, text), "limit": 100, "offset": 0}
            _same_as_pydantic(MediaPage, [page])


def test_paged_lists_keep_their_total_header(library):
    client = TestClient(app)
    for path in ("/api/videos", "/api/radio/tracks"):
        answer = client.get(path, params={"limit": 1})
        assert answer.status_code == 200 and len(answer.json()) == 1
        assert int(answer.headers["x-total-count"]) >= 2


def test_unsupported_annotations_and_missing_fields_fail_loudly():
    class Odd(BaseModel):
        values: set

    class Needed(BaseModel):
        name: str
        note: Optional[str] = None

    with pytest.raises(TypeError):
        encoder(Odd)
    with pytest.raises(ValueError):
        encoder(Needed)({"note": "x"})
    assert encoder(Needed)({"name": "a"}) == {"name": "a", "note": None}


@pytest.mark.skipif(VERSION.startswith("1."), reason="pydantic 1 has no compiled serializer")
def test_pydantic_2_writes_responses_with_its_compiled_serializer(monkeypatch):
    def refuse(model):
        raise AssertionError("python encoder used with pydantic 2")

    monkeypatch.setattr(encoded_module, "encoder", refuse)
    state = [_snapshot(output, "kiosk") for output in OUTPUTS]
    assert json.loads(encoded(OutputState, state).body) == json.loads(json.dumps(_reference(OutputState, state)))
