"""Icône et menu du plateau : canal courant, sorties d'affichage, actions."""

from __future__ import annotations

import webbrowser

import pystray

from app.quick_actions import QUICK_ACTIONS
from app.desktop.displays import DisplayOrchestrator, DisplayWatcher

from . import actions
from .display import kiosk_windows, launch_kiosk_browser
from .supervisor import BackendSupervisor
from .texts import Language
from .notify.updates import _notify_best_effort, _on_check_update, _update_text
from .urls import _admin_url


def _output_items(controls: "actions.Controls", say: Language) -> list:
    def item_for(kind: str, target: str) -> "pystray.MenuItem":
        def name() -> str:
            return say(f"{kind}_{target}")

        def on_click(icon, item):
            if not controls.toggle(kind, target):
                _notify_best_effort(icon, "Bobine", say("nothing_to_toggle", name=name()))

        return pystray.MenuItem(
            lambda item: controls.label(kind, target, name()), on_click,
            enabled=lambda item: controls.next_action(controls.states().get((kind, target))) is not None,
        )

    def on_stop_all(icon, item):
        accepted = controls.stop_all()
        if accepted < len(actions.TARGETS):
            _notify_best_effort(icon, "Bobine", say("stop_all_partial", accepted=accepted, total=len(actions.TARGETS)))

    return [*[item_for(kind, target) for kind, target in actions.TARGETS],
            pystray.MenuItem(lambda item: say("stop_all"), on_stop_all)]


def _build_menu(supervisor: BackendSupervisor, orchestrator: DisplayOrchestrator, watcher: DisplayWatcher, say: Language) -> "pystray.Menu":
    def on_reopen_projector(icon, item):
        if not orchestrator.reopen_projector():
            _notify_best_effort(icon, "Bobine", say("no_external_screen"))

    def on_quit(icon, item):
        watcher.stop()
        orchestrator.shutdown()
        kiosk_windows.close_all()
        supervisor.stop()
        icon.stop()

    def opener(path):
        return lambda icon, item: webbrowser.open(_admin_url() + path)

    def said(key: str):
        return lambda item: say(key)

    return pystray.Menu(
        pystray.MenuItem(lambda item: say("status_online" if supervisor.is_running() else "status_offline"), None, enabled=False),
        pystray.Menu.SEPARATOR,
        *_output_items(actions.Controls(_admin_url, say=say), say),
        pystray.Menu.SEPARATOR,
        *[pystray.MenuItem(said(f"open_{action.id}"), opener(action.path), default=action.path == "/") for action in QUICK_ACTIONS],
        pystray.MenuItem(said("open_kiosk"), lambda icon, item: launch_kiosk_browser()),
        pystray.MenuItem(said("reopen_projector"), on_reopen_projector),
        pystray.MenuItem(lambda item: _update_text(say), _on_check_update),
        pystray.MenuItem(said("restart"), lambda icon, item: supervisor.restart_now()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(said("quit"), on_quit),
    )
