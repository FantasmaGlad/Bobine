import tempfile
from pathlib import Path

import pytest

from app.utils.deployment import UpdateUnsupported
from app.utils.deployment_profiles import windows


@pytest.fixture
def temp_root(tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setenv("SystemRoot", "C:\\Windows")
    return tmp_path


def test_uninstall_runs_cmd_from_the_system_folder():
    command = windows.uninstall_command(Path("runner.bat"))

    assert Path(command[0]) == Path("C:\\Windows") / "System32" / "cmd.exe"
    assert command[1:] == ["/c", "runner.bat"]


def test_update_runs_powershell_from_the_system_folder(monkeypatch):
    monkeypatch.setenv("SystemRoot", "D:\\Win")

    command = windows.update_command(Path("runner.ps1"))

    assert Path(command[0]) == Path("D:\\Win") / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    assert command[-2:] == ["-File", "runner.ps1"]


def test_runner_names_are_not_predictable(temp_root):
    first = windows.write_runner(".ps1", "exit 0", "utf-8")
    second = windows.write_runner(".ps1", "exit 0", "utf-8")

    assert first != second
    assert first.parent == temp_root
    assert first.suffix == ".ps1"
    assert first.read_text(encoding="utf-8") == "exit 0"


def test_failed_download_leaves_no_installer(temp_root, monkeypatch):
    def refuse(*args, **kwargs):
        raise RuntimeError("digest mismatch")

    monkeypatch.setattr(windows, "download_with_progress", refuse)

    with pytest.raises(RuntimeError):
        windows.WindowsHandler().apply_update(download_url="https://example.invalid/setup.exe")

    assert list(temp_root.iterdir()) == []


def test_update_without_link_is_refused(temp_root):
    with pytest.raises(UpdateUnsupported):
        windows.WindowsHandler().apply_update()

    assert list(temp_root.iterdir()) == []
