import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.utils.version import get_app_version

REPO = Path(__file__).resolve().parents[2]


def test_published_reference_matches_the_code():
    result = subprocess.run([sys.executable, str(REPO / "scripts" / "generators" / "export_reference.py"), "--check"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_instance_serves_the_published_reference_of_its_version():
    response = TestClient(app).get("/api/reference")
    assert response.status_code == 200
    payload = response.json()
    assert payload["version"] == get_app_version()
    assert payload["api"] == json.loads((REPO / "docs" / "reference" / "api.json").read_text())
    assert payload["cli"] == json.loads((REPO / "docs" / "reference" / "cli.json").read_text())
    assert str(REPO) not in response.text


def test_the_reference_route_is_the_only_api_description():
    client = TestClient(app)
    for path in ("/openapi.json", "/docs", "/redoc"):
        assert client.get(path).status_code == 404, path
