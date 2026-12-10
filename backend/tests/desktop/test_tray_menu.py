import configparser
import importlib
import platform
import string
import sys
import types
from pathlib import Path

import pytest

from app.desktop.tray import refresh as tray_refresh, texts as tray_texts
from app.desktop.tray.actions import Controls
from app.desktop.tray.notify.notices import Notices
from app.desktop.tray.texts import Language
from app.utils import log_once

OUTPUT_IDS = ("cable", "network", "network_2")
REPO = Path(__file__).resolve().parents[3]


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
        self.language = "fr"
        self.settings_reads = 0

    def settings(self):
        self.settings_reads += 1
        if self.down:
            raise OSError("refusé")
        return {"ui_language": self.language}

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
    names = ("app.desktop.tray.menu", "app.desktop.tray.notify.updates")
    monkeypatch.setitem(sys.modules, "pystray", types.SimpleNamespace(Menu=Menu, MenuItem=Item))
    for name in names:
        monkeypatch.delitem(sys.modules, name, raising=False)
    tray_menu = importlib.import_module("app.desktop.tray.menu")
    monkeypatch.setattr(tray_menu.actions, "Controls", lambda admin_url, say: Controls(admin_url, backend, lambda: backend.now, say))
    supervisor = types.SimpleNamespace(is_running=lambda: not backend.down)
    yield Icon(tray_menu._build_menu(supervisor, None, None, Language(backend.settings, lambda: backend.now)))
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


FRENCH_MENU = [
    "État : en ligne", "-", "Câblé : lecture — Pause", "Réseau 1 : en pause — Reprendre", "Réseau 2 : arrêtée", "Radio câblée : en attente",
    "Radio Réseau 1 : arrêtée", "Radio Réseau 2 : arrêtée", "Couper la diffusion", "-", "Ouvrir l'administration",
    "Ouvrir le pupitre tactile", "Ouvrir l'écran cinéma", "Ouvrir en mode kiosque", "Rouvrir l'écran projecteur",
    "Aucune mise à jour disponible (cliquer pour vérifier)", "Redémarrer", "-", "Quitter",
]
ENGLISH_MENU = [
    "Status: online", "-", "Wired: playing — Pause", "Network 1: paused — Resume", "Network 2: stopped", "Wired radio: waiting",
    "Network 1 radio: stopped", "Network 2 radio: stopped", "Stop all playback", "-", "Open the administration",
    "Open the touch panel", "Open the cinema screen", "Open in kiosk mode", "Reopen the projector screen",
    "No update available (click to check)", "Restart", "-", "Quit",
]


def test_the_menu_follows_the_language_the_backend_serves(icon, backend):
    backend.states.update({("playback", "cable"): "playing", ("playback", "network"): "paused", ("radio", "cable"): "waiting"})
    shown = tray_refresh.refresh_once(icon, None)
    assert texts(icon) == FRENCH_MENU
    backend.language = "en"
    backend.now += tray_texts.LANGUAGE_TTL_SECONDS
    assert tray_refresh.refresh_once(icon, shown) != shown and icon.redraws == 2
    assert texts(icon) == ENGLISH_MENU


def test_the_last_language_is_kept_while_the_backend_is_down(backend):
    backend.language = "en"
    say = Language(backend.settings, lambda: backend.now)
    assert say("quit") == "Quit" and say("restart") == "Restart" and backend.settings_reads == 1
    backend.down = True
    backend.now += tray_texts.LANGUAGE_TTL_SECONDS
    assert say("quit") == "Quit" and say("restart") == "Restart" and backend.settings_reads == 2
    backend.now += tray_texts.LANGUAGE_RETRY_SECONDS
    assert say("quit") == "Quit" and backend.settings_reads == 3


def test_an_unknown_language_leaves_the_tray_in_french():
    assert Language(lambda: {"ui_language": "de"}, lambda: 0.0)("quit") == "Quitter"
    assert Language(lambda: ["en"], lambda: 0.0)("quit") == "Quitter"


def test_every_text_exists_in_both_languages_with_the_same_fields():
    fields = string.Formatter().parse
    for key, (french, english) in tray_texts.TEXTS.items():
        assert french and english, key
        assert {name for _, name, _, _ in fields(french) if name} == {name for _, name, _, _ in fields(english) if name}, key


def test_the_tray_speaks_the_languages_of_the_interface():
    from app.settings import ui_language

    assert (tray_texts.LANGUAGES, tray_texts.DEFAULT_LANGUAGE) == (ui_language.LANGUAGES, ui_language.DEFAULT_LANGUAGE)
    desktop = configparser.ConfigParser(interpolation=None, strict=False)
    desktop.optionxform = str
    desktop.read_string((REPO / "packaging/linux/bobine.desktop").read_text(encoding="utf-8"))
    stop = desktop["Desktop Action stop"]
    assert (stop["Name[fr]"], stop["Name"]) == tray_texts.TEXTS["stop_all"]


@pytest.mark.parametrize(("language", "title", "message"), [
    ("fr", "Bobine — port de repli", "Le port 1903 est occupé : Bobine écoute sur le port 1904. Autres appareils : "
     "http://<adresse>:1904. Si un pare-feu est actif, ouvrez ce port (firewalld : 1903 seulement)."),
    ("en", "Bobine — fallback port", "Port 1903 is in use: Bobine listens on port 1904. Other devices: "
     "http://<address>:1904. If a firewall is active, open this port (firewalld: 1903 only)."),
])
def test_the_fallback_port_is_announced_in_the_language_served(icon, monkeypatch, language, title, message):
    tray_updates = sys.modules["app.desktop.tray.notify.updates"]
    notified = []
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(tray_updates, "read_runtime", lambda: {"port": 1904, "fallback": True, "preferred": 1903})
    monkeypatch.setattr(icon, "notify", lambda text, heading: notified.append((heading, text)), raising=False)
    notices = Notices(lambda url: [{"id": "port_fallback", "enabled": True}], lambda: 0.0)
    tray_updates._port_fallback_notice(icon, Language(lambda: {"ui_language": language}, lambda: 0.0), notices)
    assert notified == [(title, message)]


def test_an_available_update_is_offered_in_the_language_served(icon, monkeypatch):
    tray_updates = sys.modules["app.desktop.tray.notify.updates"]
    monkeypatch.setitem(tray_updates._update_state, "has_update", True)
    monkeypatch.setitem(tray_updates._update_state, "latest_version", "7.1.0")
    assert tray_updates._update_text(tray_texts.french) == "Mise à jour disponible (7.1.0) — Télécharger"
    assert tray_updates._update_text(Language(lambda: {"ui_language": "en"}, lambda: 0.0)) == "Update available (7.1.0) — Download"
