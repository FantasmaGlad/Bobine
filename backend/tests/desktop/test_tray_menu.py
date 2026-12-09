import importlib
import platform
import sys
import types

import pytest

from app.desktop.tray import refresh as tray_refresh
from app.desktop.tray.actions import Controls
from app.utils import log_once

OUTPUT_IDS = ("cable", "network", "network_2")


class Item:

    def __init__(self, text, action, enabled=True, default=False):
        self._text, self._enabled, self.action, self.visible = text, enabled, action, True

    @property
    def text(self):
        return self._text(self) if callable(self._text) else self._text

    @property
    def enabled(self):
        return self._enabled(self) if callable(self._enabled) else self._enabled


class Menu:
    SEPARATOR = Item("-", None)

    def __init__(self, *items):
        self.items = items


class Backend:

    def __init__(self):
        self.states = {(kind, output): "idle" for kind in ("playback", "radio") for output in OUTPUT_IDS}
        self.down = False
        self.now = 0.0

    def __call__(self, method, url, timeout):
        if self.down:
            raise OSError("refusé")
        return [{"id": output, "playback": {"state": self.states[("playback", output)]}, "radio": {"state": self.states[("radio", output)]}}
                for output in OUTPUT_IDS]


class Icon:

    def __init__(self, menu):
        self.menu, self.redraws = menu, 0

    def update_menu(self):
        self.redraws += 1


@pytest.fixture
def backend():
    return Backend()


@pytest.fixture
def icon(monkeypatch, backend):
    names = ("app.desktop.tray.menu", "app.desktop.tray.updates")
    monkeypatch.setitem(sys.modules, "pystray", types.SimpleNamespace(Menu=Menu, MenuItem=Item))
    for name in names:
        monkeypatch.delitem(sys.modules, name, raising=False)
    tray_menu = importlib.import_module("app.desktop.tray.menu")
    monkeypatch.setattr(tray_menu.actions, "Controls", lambda admin_url: Controls(admin_url, backend, lambda: backend.now))
    supervisor = types.SimpleNamespace(is_running=lambda: not backend.down)
    yield Icon(tray_menu._build_menu(supervisor, None, None))
    for name in names:
        sys.modules.pop(name, None)


def texts(icon):
    return [item.text for item in icon.menu.items]


def test_the_menu_is_redrawn_when_an_output_changes_state(icon, backend):
    shown = tray_refresh.refresh_once(icon, None)
    assert icon.redraws == 1 and "Câblé : arrêtée" in texts(icon)
    assert tray_refresh.refresh_once(icon, shown) == shown and icon.redraws == 1
    backend.states[("playback", "cable")] = "playing"
    backend.now += tray_refresh.MENU_REFRESH_INTERVAL_SECONDS
    shown = tray_refresh.refresh_once(icon, shown)
    assert icon.redraws == 2 and "Câblé : lecture — Pause" in texts(icon)


def test_the_menu_is_redrawn_when_the_backend_stops_and_comes_back(icon, backend):
    shown = tray_refresh.refresh_once(icon, None)
    assert texts(icon)[0] == "État : en ligne"
    backend.down = True
    backend.now += tray_refresh.MENU_REFRESH_INTERVAL_SECONDS
    shown = tray_refresh.refresh_once(icon, shown)
    assert icon.redraws == 2 and texts(icon)[0] == "État : hors ligne" and "Câblé : hors ligne" in texts(icon)
    assert tray_refresh.refresh_once(icon, shown) == shown and icon.redraws == 2


def test_on_macos_the_redraw_is_handed_to_the_main_thread(icon, monkeypatch):
    queued = []
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    monkeypatch.setitem(sys.modules, "PyObjCTools", types.SimpleNamespace(AppHelper=types.SimpleNamespace(callAfter=queued.append)))
    tray_refresh.refresh_once(icon, None)
    assert queued == [icon.update_menu] and icon.redraws == 0


def test_a_redraw_that_fails_is_logged_once_and_tried_again(icon, monkeypatch, caplog):
    waits = []

    def wait(seconds):
        waits.append(seconds)
        if len(waits) > 3:
            raise StopIteration

    def refused():
        raise RuntimeError("plateau fermé")

    monkeypatch.setattr(icon, "update_menu", refused)
    log_once._failing.discard("tray:menu")
    with caplog.at_level("WARNING", logger=tray_refresh.logger.name), pytest.raises(StopIteration):
        tray_refresh.refresh_loop(icon, wait)
    assert waits == [tray_refresh.MENU_REFRESH_INTERVAL_SECONDS] * 4
    assert caplog.text.count("plateau fermé") == 1
    log_once._failing.discard("tray:menu")


def test_the_running_tray_keeps_its_menu_fresh(icon, monkeypatch):
    started = []

    class RunningIcon:

        def __init__(self, name, image, title, menu):
            self.menu = menu

        def run(self):
            started.append("run")

    monkeypatch.setattr(sys.modules["pystray"], "Icon", RunningIcon, raising=False)
    monkeypatch.delitem(sys.modules, "app.desktop.tray.entry", raising=False)
    tray = importlib.import_module("app.desktop.tray.entry")
    monkeypatch.setattr(sys, "argv", ["tray", "--minimized"])
    for name in ("_ensure_launch_agent_macos", "_ensure_desktop_shortcut"):
        monkeypatch.setattr(tray, name, lambda: None)
    monkeypatch.setattr(tray, "is_backend_running", lambda: False)
    monkeypatch.setattr(tray, "_acquire_single_instance_lock", lambda: True)
    monkeypatch.setattr(tray.kiosk_windows, "remove_abandoned", lambda: None)
    monkeypatch.setattr(tray, "BackendSupervisor", lambda command: types.SimpleNamespace(start=lambda: None, is_running=lambda: False))
    monkeypatch.setattr(tray, "_start_displays", lambda: (None, None))
    monkeypatch.setattr(tray, "_load_icon_image", lambda: None)
    monkeypatch.setattr(tray, "_background", lambda target, name, *args: started.append((target, args)))
    tray.run()
    sys.modules.pop("app.desktop.tray.entry", None)
    loops = [args for target, args in started[:-1] if target is tray.refresh_loop]
    assert started[-1] == "run" and len(loops) == 1 and isinstance(loops[0][0], RunningIcon)
