import logging
import subprocess

from app.updates import local_build
from app.host import version
from app.utils import ffmpeg_binaries


def _refuse(*args, **kwargs):
    raise subprocess.CalledProcessError(128, "git", stderr="fatal: not a git repository")


def test_unreadable_git_head_is_logged(tmp_path, monkeypatch, caplog):
    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(version, "_app_root", lambda: tmp_path)
    monkeypatch.setattr(version.subprocess, "run", _refuse)

    with caplog.at_level(logging.DEBUG, logger=version.logger.name):
        assert version._git_head_short() is None

    assert str(tmp_path) in caplog.text


def test_unreadable_git_listing_is_logged(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(local_build.subprocess, "run", _refuse)

    with caplog.at_level(logging.DEBUG, logger=local_build.logger.name):
        assert local_build.git_lines(["describe", "--tags"], tmp_path) == []

    assert "git describe" in caplog.text


def test_missing_media_binary_is_logged(tmp_path, monkeypatch, caplog):
    monkeypatch.delenv("BOBINE_PROBE_BIN", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))

    with caplog.at_level(logging.WARNING, logger=ffmpeg_binaries.logger.name):
        assert ffmpeg_binaries._resolve_binary("BOBINE_PROBE_BIN", "bobine-absent-tool") == "bobine-absent-tool"

    assert "bobine-absent-tool introuvable" in caplog.text
