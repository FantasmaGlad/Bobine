import os
import time

import pytest

from app.desktop import kiosk_windows
from app.desktop.chromium import KIOSK_FLAGS
from app.desktop.kiosk_windows import (
    PROFILE_PREFIX, STARTUP_GRACE_SECONDS, KioskWindows, abandoned_profiles, kiosk_arguments, profile_in_use,
)
from app.desktop.system import linux, macos, other, windows

LIVE_PID = os.getpid()


class Browser:
    def __init__(self, profile_dir, running=True, lock_name="SingletonLock", deaf=False):
        self.profile_dir, self.running, self.deaf = profile_dir, running, deaf
        self.terminated = self.killed = False
        self.lock = os.path.join(profile_dir, lock_name) if lock_name else None
        if self.lock and not os.path.lexists(self.lock):
            os.symlink(f"host-{LIVE_PID}", self.lock)

    def poll(self):
        return None if self.running else 0

    def terminate(self):
        self.terminated = True
        if not self.deaf:
            self.exit()

    def wait(self, timeout=None):
        if self.running:
            raise TimeoutError("still running")
        return 0

    def kill(self):
        self.killed = True
        self.exit()

    def exit(self):
        self.running = False
        if self.lock and os.path.lexists(self.lock):
            os.remove(self.lock)


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def _kiosk(tmp_path, launcher, clock=None):
    counter = iter(range(100))

    def factory():
        profile = tmp_path / f"{PROFILE_PREFIX}{next(counter)}"
        profile.mkdir()
        return str(profile)

    return KioskWindows(launcher, profile_factory=factory, temp_dir=lambda: str(tmp_path), clock=clock or Clock())


def _old(path):
    past = time.time() - STARTUP_GRACE_SECONDS - 1
    os.utime(path, (past, past), follow_symlinks=False)


def test_the_kiosk_opens_in_a_profile_of_its_own_kept_for_the_tray_session(tmp_path):
    launched = []
    kiosk = _kiosk(tmp_path, lambda url, arguments, profile: launched.append((arguments, profile)) or Browser(profile))
    assert kiosk.open("http://k") and kiosk.open("http://k")
    first, second = launched
    assert first[0] == [f"--user-data-dir={first[1]}", *KIOSK_FLAGS, "http://k"] == kiosk_arguments("http://k", first[1])
    assert first[1] == second[1] and os.path.isdir(first[1])
    assert os.listdir(tmp_path) == [f"{PROFILE_PREFIX}0"]


def test_quitting_stops_the_kiosks_and_removes_the_profile(tmp_path):
    browsers = []
    kiosk = _kiosk(tmp_path, lambda url, arguments, profile: browsers.append(Browser(profile)) or browsers[-1])
    kiosk.open("http://k")
    kiosk.open("http://k")
    kiosk.close_all()
    assert all(browser.terminated for browser in browsers)
    assert os.listdir(tmp_path) == []
    kiosk.open("http://k")
    assert os.listdir(tmp_path) == [f"{PROFILE_PREFIX}1"]


def test_a_kiosk_deaf_to_the_stop_request_is_killed(tmp_path, caplog):
    browsers = []
    kiosk = _kiosk(tmp_path, lambda url, arguments, profile: browsers.append(Browser(profile, deaf=True)) or browsers[-1])
    kiosk.open("http://k")
    with caplog.at_level("WARNING"):
        kiosk.close_all()
    assert browsers[0].killed and caplog.records
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("lock_name", ["SingletonLock", "lockfile", "lock"])
def test_a_profile_locked_by_a_browser_the_tray_does_not_hold_is_kept(tmp_path, lock_name):
    clock = Clock()
    browsers = []
    kiosk = _kiosk(tmp_path, lambda url, arguments, profile: browsers.append(Browser(profile, running=False, lock_name=lock_name)) or browsers[-1], clock)
    kiosk.open("http://k")
    clock.now += STARTUP_GRACE_SECONDS + 1
    kiosk.close_all()
    assert os.path.isdir(browsers[0].profile_dir) and not browsers[0].terminated


@pytest.mark.parametrize(("waited", "kept"), [(STARTUP_GRACE_SECONDS - 1, True), (STARTUP_GRACE_SECONDS + 1, False)])
def test_a_browser_started_by_a_launcher_that_already_left_keeps_its_profile_while_it_starts(tmp_path, waited, kept):
    clock = Clock()
    kiosk = _kiosk(tmp_path, lambda url, arguments, profile: Browser(profile, running=False, lock_name=None), clock)
    kiosk.open("http://k")
    clock.now += waited
    kiosk.close_all()
    assert os.path.isdir(tmp_path / f"{PROFILE_PREFIX}0") is kept


@pytest.mark.parametrize("failure", [None, OSError("exec")])
def test_a_kiosk_that_does_not_start_leaves_no_profile(tmp_path, caplog, failure):
    def launcher(url, arguments, profile):
        if failure:
            raise failure
        return None

    kiosk = _kiosk(tmp_path, launcher)
    with caplog.at_level("WARNING"):
        assert kiosk.open("http://k") is False
    assert os.listdir(tmp_path) == []
    assert bool(caplog.records) is bool(failure)


def test_without_room_for_a_profile_the_kiosk_is_refused_and_the_failure_logged(tmp_path, caplog):
    def no_room():
        raise OSError(28, "No space left on device")

    launched = []
    kiosk = KioskWindows(lambda *call: launched.append(call), profile_factory=no_room)
    with caplog.at_level("WARNING"):
        assert kiosk.open("http://k") is False
    assert launched == [] and caplog.records


def test_a_lock_left_by_a_dead_browser_does_not_keep_the_profile(tmp_path):
    os.symlink("host-4242", tmp_path / "SingletonLock")
    assert profile_in_use(str(tmp_path), pid_exists=lambda pid: pid != 4242) is False
    assert profile_in_use(str(tmp_path), pid_exists=lambda pid: pid == 4242) is True
    os.remove(tmp_path / "SingletonLock")
    os.symlink("127.0.1.1:+4242", tmp_path / "lock")
    assert profile_in_use(str(tmp_path), pid_exists=lambda pid: pid != 4242) is False
    os.remove(tmp_path / "lock")
    (tmp_path / "lockfile").write_bytes(b"")
    assert profile_in_use(str(tmp_path), pid_exists=lambda pid: False) is True


def test_profiles_left_by_a_stopped_tray_are_removed_unless_locked_or_just_created(tmp_path):
    names = ("left", "held", "starting")
    left, held, starting = (tmp_path / f"{PROFILE_PREFIX}{name}" for name in names)
    foreign = tmp_path / "other-profile"
    for folder in (left, held, starting, foreign):
        folder.mkdir()
    os.symlink(f"host-{LIVE_PID}", held / "SingletonLock")
    for folder in (left, held, foreign):
        _old(folder)
    kiosk = _kiosk(tmp_path, lambda url, arguments, profile: Browser(profile, lock_name=None))
    kiosk.open("http://k")
    _old(tmp_path / f"{PROFILE_PREFIX}0")
    assert abandoned_profiles(str(tmp_path), time.time()) == sorted([str(tmp_path / f"{PROFILE_PREFIX}0"), str(left)])
    kiosk.remove_abandoned()
    assert sorted(os.listdir(tmp_path)) == sorted([f"{PROFILE_PREFIX}0", held.name, starting.name, foreign.name])


def test_a_link_named_like_a_profile_is_never_followed(tmp_path):
    target = tmp_path / "kept"
    target.mkdir()
    os.symlink(target, tmp_path / f"{PROFILE_PREFIX}link")
    _old(tmp_path / f"{PROFILE_PREFIX}link")
    assert abandoned_profiles(str(tmp_path), time.time()) == []


def test_removal_is_repeated_while_a_stopped_browser_still_writes(tmp_path, monkeypatch):
    profile = tmp_path / f"{PROFILE_PREFIX}0"
    profile.mkdir()
    attempts = []
    real = kiosk_windows.shutil.rmtree

    def rmtree(path, ignore_errors=False):
        attempts.append(path)
        if len(attempts) > 2:
            real(path, ignore_errors=ignore_errors)

    monkeypatch.setattr(kiosk_windows.shutil, "rmtree", rmtree)
    monkeypatch.setattr(kiosk_windows.time, "sleep", lambda seconds: None)
    kiosk_windows._remove_unless_used(str(profile), 5.0)
    assert len(attempts) == 3 and not profile.exists()


def test_linux_gives_firefox_the_profile_when_no_chromium_is_installed(monkeypatch):
    commands = []
    monkeypatch.setattr(linux.shutil, "which", lambda name: "/usr/bin/firefox" if name == "firefox" else None)
    monkeypatch.setattr(linux.subprocess, "Popen", lambda command, **options: commands.append(command) or "process")
    assert linux.launch_kiosk("http://k", kiosk_arguments("http://k", "/p"), "/p") == "process"
    assert commands == [["/usr/bin/firefox", "--profile", "/p", "--kiosk", "http://k"]]


def test_linux_and_windows_start_chromium_with_the_profile_arguments(monkeypatch):
    commands = []
    arguments = kiosk_arguments("http://k", "/p")
    for module in (linux, windows):
        monkeypatch.setattr(module, "find_kiosk_browser", lambda which, exists, environ: "browser")
        monkeypatch.setattr(module, "set_display_always_on", lambda enabled: None)
        monkeypatch.setattr(module.subprocess, "Popen", lambda command, **options: commands.append(command) or "process")
        assert module.launch_kiosk("http://k", arguments, "/p") == "process"
    assert commands == [["browser", *arguments], ["browser", *arguments]]


def test_macos_opens_a_new_browser_instance_with_the_profile_arguments(monkeypatch):
    commands = []
    arguments = kiosk_arguments("http://k", "/p")
    monkeypatch.setattr(macos.Path, "exists", lambda path: path.name == "Chromium.app")
    monkeypatch.setattr(macos.subprocess, "Popen", lambda command, **options: commands.append(command) or "process")
    monkeypatch.setattr(macos.threading, "Thread", lambda **options: type("Idle", (), {"start": lambda self: None})())
    assert macos.launch_kiosk("http://k", arguments, "/p") == "process"
    assert commands == [["open", "-na", "/Applications/Chromium.app", "--args", *arguments]]


def test_without_a_known_browser_nothing_is_started(monkeypatch):
    monkeypatch.setattr(linux.shutil, "which", lambda name: None)
    monkeypatch.setattr(macos.Path, "exists", lambda path: False)
    assert linux.launch_kiosk("http://k", [], "/p") is None
    assert macos.launch_kiosk("http://k", [], "/p") is None
    assert other.launch_kiosk("http://k", [], "/p") is None
