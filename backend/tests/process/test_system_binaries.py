import logging
import os
import stat

import pytest

from app.process.spawn import registry, system_binary, system_command, windows


def _executable(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


@pytest.fixture
def system(tmp_path, monkeypatch):
    known = tmp_path / "system"
    known.mkdir()
    monkeypatch.setattr(registry, "_resolved", {})
    monkeypatch.setattr(registry._platform(), "system_directories", lambda: (str(known),))
    monkeypatch.setenv("PATH", str(tmp_path / "path"))
    return tmp_path


def test_known_directory_wins_over_the_search_path(system):
    _executable(system / "path" / "probe-tool")
    known = _executable(system / "system" / "probe-tool")

    assert system_binary("probe-tool") == str(known)


def test_search_path_is_the_logged_fallback(system, caplog):
    found = _executable(system / "path" / "probe-tool")

    with caplog.at_level(logging.INFO, logger=registry.logger.name):
        assert system_binary("probe-tool") == str(found)
        assert system_binary("probe-tool") == str(found)

    assert [record.getMessage() for record in caplog.records].count(
        f"probe-tool missing from the system directories, taken from the PATH: {found}"
    ) == 1


def test_missing_binary_is_looked_up_again_once_installed(system):
    assert system_binary("probe-tool") is None

    known = _executable(system / "system" / "probe-tool")

    assert system_binary("probe-tool") == str(known)


def test_command_starts_with_the_resolved_path(system):
    known = _executable(system / "system" / "probe-tool")

    assert system_command("probe-tool", "-n", "value") == [str(known), "-n", "value"]


def test_command_for_a_missing_binary_raises(system):
    with pytest.raises(FileNotFoundError):
        system_command("probe-tool")


def test_windows_directories_follow_the_system_root(monkeypatch):
    monkeypatch.setenv("SystemRoot", os.path.join("D:", "Win"))

    system32, powershell = windows.system_directories()

    assert system32 == os.path.join("D:", "Win", "System32")
    assert powershell == os.path.join(system32, "WindowsPowerShell", "v1.0")
