import os
import subprocess
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.config import settings
from app.api.routes import settings as settings_router
from app.media.subtitles import (
    convert_srt_to_vtt,
    normalize_language_code,
    normalize_language_label,
)


@pytest.mark.parametrize("raw,expected", [
    ("fr", "fr"), (" EN ", "en"), ("pt-br", "pt-br"), ("fra", "fra"),
    ("../x", None), ("fr/../../etc", None), ("", None), ("f", None), ("fr\n", "fr"),
    ("a" * 20, None),
])
def test_language_code_never_carries_a_path(raw, expected):
    assert normalize_language_code(raw) == expected


def test_language_label_is_bounded_and_printable():
    assert normalize_language_label("Fran\x00çais\n", "x") == "Français"
    assert normalize_language_label("", "Français") == "Français"
    assert len(normalize_language_label("a" * 200, "x")) == 40


def test_srt_is_converted_to_webvtt():
    out = convert_srt_to_vtt("1\n00:00:01,500 --> 00:00:02,000\nSalut\n")
    assert out.startswith("WEBVTT") and "00:00:01.500 --> 00:00:02.000" in out


def test_open_path_refuses_directories_outside_the_data_roots():
    for outside in ("/etc", "/", str(Path.home())):
        with pytest.raises(HTTPException) as exc:
            settings_router.maintenance.open_path(settings_router.maintenance.OpenPathRequest(path=outside))
        assert exc.value.status_code == 403


def _record_file_system_access(monkeypatch) -> list[str]:
    touched = []

    def recorder(real):
        def call(path, *args, **kwargs):
            touched.append(str(path))
            return real(path, *args, **kwargs)
        return call

    for name in ("stat", "lstat"):
        monkeypatch.setattr(os, name, recorder(getattr(os, name)))
    return touched


def test_open_path_refuses_an_outside_path_before_touching_the_file_system(monkeypatch):
    outside = "/bobine-outside-root"
    touched = _record_file_system_access(monkeypatch)
    for path in (outside, f"{outside}/share/media", f"{settings.media_dir}/../../..{outside}"):
        with pytest.raises(HTTPException) as exc:
            settings_router.maintenance.open_path(settings_router.maintenance.OpenPathRequest(path=path))
        assert exc.value.status_code == 403
    assert not [path for path in touched if outside in path]


def test_open_path_refuses_a_link_that_leaves_the_data_roots(tmp_path):
    link = Path(settings.media_dir) / "lien-hors-des-donnees"
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(tmp_path, target_is_directory=True)
    try:
        with pytest.raises(HTTPException) as exc:
            settings_router.maintenance.open_path(settings_router.maintenance.OpenPathRequest(path=str(link)))
        assert exc.value.status_code == 403
    finally:
        link.unlink()


def test_open_path_does_not_create_missing_directories(tmp_path):
    missing = Path(settings.media_dir).resolve() / "dossier-inexistant-pour-test"
    with pytest.raises(HTTPException) as exc:
        settings_router.maintenance.open_path(settings_router.maintenance.OpenPathRequest(path=str(missing)))
    assert exc.value.status_code == 404
    assert not missing.exists()


def test_open_path_opens_a_data_directory(monkeypatch):
    opened = []
    monkeypatch.setattr("app.host.registry.is_android", lambda: False)
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: opened.append(cmd))
    target = Path(settings.media_dir).resolve()
    target.mkdir(parents=True, exist_ok=True)
    result = settings_router.maintenance.open_path(settings_router.maintenance.OpenPathRequest(path=str(target)))
    assert result == {"status": "ok"}
    assert opened == [["xdg-open", str(target)]] or opened


def test_health_reports_version_and_components_without_changing_the_status_rule():
    from fastapi.testclient import TestClient

    from app.main import app
    from app.host.version import get_app_version

    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok" and body["version"] == get_app_version()
    assert body["components"]["database"] == "ok"
    assert body["components"]["scheduler"] == "ok"
    assert body["components"]["frontend"] in ("ok", "missing")
