from pathlib import Path

import pytest

from app.host.deployment_profiles import linux_desktop
from app.host.deployment_profiles.linux_desktop import LinuxDesktopHandler


@pytest.fixture()
def handler(monkeypatch):
    calls = []
    monkeypatch.setattr(LinuxDesktopHandler, "_is_git_clone", lambda self: False)
    monkeypatch.setattr(LinuxDesktopHandler, "restart_services", lambda self: None)
    monkeypatch.setattr(linux_desktop, "download_with_progress",
                        lambda url, path, digest, **kwargs: Path(path).write_bytes(b"paquet"))
    monkeypatch.setattr(linux_desktop, "run_checked", lambda command, **kwargs: calls.append(command))
    return LinuxDesktopHandler(), calls


def test_deb_is_installed_by_apt_get_with_its_dependencies(handler, monkeypatch):
    update, calls = handler
    monkeypatch.setattr(linux_desktop.shutil, "which", lambda name: f"/usr/bin/{name}" if name == "apt-get" else None)
    update.apply_update(download_url="https://example.org/bobine_5.1.1_amd64.deb")
    command = calls[0]
    assert command[:5] == ["pkexec", "sh", "-c", linux_desktop._SENTINEL_SCRIPT, "sh"]
    assert command[5:11] == ["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", "--allow-downgrades"]
    assert "--allow-downgrades" in command and command[-1].endswith("bobine_update.deb")


def test_dpkg_remains_only_without_apt_get(handler, monkeypatch):
    update, calls = handler
    monkeypatch.setattr(linux_desktop.shutil, "which", lambda name: None)
    update.apply_update(download_url="https://example.org/bobine_5.1.1_amd64.deb")
    assert calls[0][5:8] == ["dpkg", "-i", calls[0][-1]]


def test_sentinel_is_created_by_root_in_run_not_tmp():
    assert linux_desktop.SELF_UPDATE_SENTINEL.startswith("/run/")
    assert "/tmp/" not in linux_desktop._SENTINEL_SCRIPT


class _Result:
    def __init__(self, returncode):
        self.returncode = returncode
        self.stderr = "refus"


@pytest.fixture()
def commands(monkeypatch):
    seen = []
    codes = []

    def run(command, **kwargs):
        seen.append((command, kwargs))
        return _Result(codes.pop(0) if codes else 0)

    monkeypatch.setattr(linux_desktop.subprocess, "run", run)
    monkeypatch.setattr(linux_desktop.time, "sleep", lambda seconds: None)
    return seen, codes


def test_restart_asks_systemd_without_a_shell_then_exits(commands, monkeypatch):
    seen, _ = commands
    exits = []
    monkeypatch.setattr(linux_desktop.os, "_exit", exits.append)
    linux_desktop._restart_then_exit()
    command, options = seen[0]
    assert command == ["systemctl", "--user", "--no-block", "restart", "bobine.service"]
    assert options["timeout"] == linux_desktop.RESTART_TIMEOUT_SECONDS and "shell" not in options
    assert exits == [0]


def test_restart_still_exits_when_systemd_refuses(commands, monkeypatch, caplog):
    _, codes = commands
    codes.append(5)
    exits = []
    monkeypatch.setattr(linux_desktop.os, "_exit", exits.append)
    with caplog.at_level("WARNING"):
        linux_desktop._restart_then_exit()
    assert exits == [0]
    assert "code 5" in caplog.text


@pytest.mark.parametrize(("pkg_fmt", "first", "count"), [
    (".deb", ["pkexec", "apt-get", "remove", "-y", "bobine"], 3),
    (".rpm", ["pkexec", "dnf", "remove", "-y", "bobine"], 2),
    (".pkg.tar.zst", ["pkexec", "pacman", "-Rns", "--noconfirm", "bobine"], 2),
])
def test_uninstall_commands_are_argument_lists_per_package_format(pkg_fmt, first, count):
    listed = linux_desktop.uninstall_commands(pkg_fmt)
    assert listed[0] == first and len(listed) == count
    assert all("sh" not in command for command in listed)


def test_uninstall_stops_at_the_first_command_that_succeeds(commands):
    seen, codes = commands
    codes.extend([1, 0])
    linux_desktop._uninstall_after_reply(linux_desktop.uninstall_commands(".deb"))
    assert [command for command, _ in seen] == [["pkexec", "apt-get", "remove", "-y", "bobine"], ["pkexec", "dpkg", "-P", "bobine"]]
    assert all(options["timeout"] == linux_desktop.UNINSTALL_TIMEOUT_SECONDS for _, options in seen)


def test_uninstall_reports_when_every_command_fails(commands, caplog):
    _, codes = commands
    codes.extend([1, 1, 1])
    with caplog.at_level("ERROR"):
        linux_desktop._uninstall_after_reply(linux_desktop.uninstall_commands(".deb"))
    assert "no removal command succeeded" in caplog.text
