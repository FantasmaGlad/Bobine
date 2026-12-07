import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

from fastapi.testclient import TestClient

from app.api.contract import ROW_ID_MAX, ROW_ID_MIN
from app.database import init_db
from app.main import app

SPEC = app.openapi()
SCHEMAS = SPEC["components"]["schemas"]
IDENTIFIER = re.compile(r"(^|_)ids?$")


def _integers(schema: dict) -> list[dict]:
    found = [schema] if schema.get("type") == "integer" else []
    for part in schema.get("anyOf", []):
        found += _integers(part)
    if "items" in schema:
        found += _integers(schema["items"])
    return found


def _parameters() -> list[tuple[str, str, str, str]]:
    return [
        (method.upper(), path, parameter["in"], parameter["name"])
        for path, methods in SPEC["paths"].items()
        for method, operation in methods.items()
        for parameter in operation.get("parameters", [])
        if IDENTIFIER.search(parameter["name"]) and _integers(parameter["schema"])
    ]


def _referenced(node, seen: set[str]) -> set[str]:
    if isinstance(node, dict):
        name = node.get("$ref", "").rsplit("/", 1)[-1]
        if name and name not in seen:
            seen.add(name)
            _referenced(SCHEMAS[name], seen)
        for value in node.values():
            _referenced(value, seen)
    elif isinstance(node, list):
        for value in node:
            _referenced(value, seen)
    return seen


def _body_identifiers() -> list[tuple[str, str]]:
    bodies = [operation["requestBody"] for methods in SPEC["paths"].values() for operation in methods.values() if "requestBody" in operation]
    return sorted(
        (name, field)
        for name in _referenced(bodies, set())
        for field, schema in SCHEMAS[name].get("properties", {}).items()
        if IDENTIFIER.search(field) and _integers(schema)
    )


@pytest.fixture(scope="module")
def client():
    init_db()
    return TestClient(app, raise_server_exceptions=False)


def test_identifiers_are_found_in_paths_queries_and_bodies():
    places = {place for _method, _path, place, _name in _parameters()}
    assert places == {"path", "query"}
    assert ("PlaylistItemInput", "video_id") in _body_identifiers()


@pytest.mark.parametrize(("method", "path", "place", "name"), _parameters())
@pytest.mark.parametrize("value", [ROW_ID_MAX + 1, ROW_ID_MIN - 1])
def test_identifier_out_of_range_is_refused(client, method, path, place, name, value):
    url = re.sub(r"\{(\w+)\}", lambda match: str(value) if place == "path" and match.group(1) == name else "1", path)
    answer = client.request(method, url, params={name: value} if place == "query" else None)
    assert answer.status_code == 422
    assert [place, name] in [error["loc"][:2] for error in answer.json()["detail"]["errors"]]


@pytest.mark.parametrize(("model", "field"), _body_identifiers())
def test_body_identifier_is_bounded(model, field):
    for schema in _integers(SCHEMAS[model]["properties"][field]):
        assert float(schema["minimum"]) == float(ROW_ID_MIN)
        assert float(schema["maximum"]) == float(ROW_ID_MAX)


def test_body_identifier_out_of_range_is_refused(client):
    answer = client.post("/api/playlists", json={"name": "Hors plage", "items": [{"video_id": ROW_ID_MAX + 1}]})
    assert answer.status_code == 422
    assert answer.json()["detail"]["code"] == "invalid"


def test_identifier_at_the_edge_is_looked_up(client):
    assert client.get(f"/api/videos/{ROW_ID_MAX}").status_code == 404
    assert client.get(f"/api/videos/{ROW_ID_MIN}").status_code == 404


@pytest.mark.parametrize(("action", "key"), [("load", "video_id"), ("load_playlist", "playlist_id"), ("load_background", "background_id")])
def test_command_identifier_out_of_range_is_refused(client, action, key):
    answer = client.post(f"/api/outputs/cable/playback/{action}", json={key: ROW_ID_MAX + 1})
    assert answer.status_code == 422
    assert answer.json()["detail"]["code"] == "invalid_params"
