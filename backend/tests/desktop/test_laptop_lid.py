import sys
from types import SimpleNamespace

import psutil

from starlette.testclient import TestClient

from app.main import app


def test_macbook_lid_setting_is_not_offered(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(psutil, "sensors_battery", lambda: SimpleNamespace(percent=80))
    client = TestClient(app)
    assert client.get("/api/settings/laptop-lid").json() == {"has_lid": False, "prevent_sleep": False}
    assert client.post("/api/settings/laptop-lid", json={"prevent_sleep": True}).status_code == 409
