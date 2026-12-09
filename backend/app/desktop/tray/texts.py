"""Textes du plateau en français et en anglais, dans la langue que sert le backend."""

from __future__ import annotations

import http.client
import threading
import time
import urllib.error
from collections.abc import Callable

from app.outputs import OUTPUTS
from app.quick_actions import QUICK_ACTIONS

LANGUAGES = ("fr", "en")
DEFAULT_LANGUAGE = LANGUAGES[0]
LANGUAGE_TTL_SECONDS = 15.0
LANGUAGE_RETRY_SECONDS = 2.0

TEXTS: dict[str, tuple[str, str]] = {
    "status_online": ("État : en ligne", "Status: online"),
    "status_offline": ("État : hors ligne", "Status: offline"),
    **{f"playback_{output.id}": (output.label, output.label_en) for output in OUTPUTS},
    **{f"radio_{output.id}": (output.radio_label, output.radio_label_en) for output in OUTPUTS},
    "state_playing": ("lecture", "playing"),
    "state_paused": ("en pause", "paused"),
    "state_waiting": ("en attente", "waiting"),
    "state_playlist_waiting": ("en attente", "waiting"),
    "state_idle": ("arrêtée", "stopped"),
    "state_stopped": ("arrêtée", "stopped"),
    "output_offline": ("{name} : hors ligne", "{name}: offline"),
    "output_state": ("{name} : {state}", "{name}: {state}"),
    "output_pause": ("{name} : {state} — Pause", "{name}: {state} — Pause"),
    "output_play": ("{name} : {state} — Reprendre", "{name}: {state} — Resume"),
    "nothing_to_toggle": ("{name} : rien à mettre en pause ni à reprendre.", "{name}: nothing to pause or resume."),
    "stop_all": ("Couper la diffusion", "Stop all playback"),
    "stop_all_partial": ("Diffusion arrêtée sur {accepted} sortie(s) sur {total}.", "Playback stopped on {accepted} of {total} outputs."),
    **{f"open_{action.id}": (action.name, action.name_en) for action in QUICK_ACTIONS},
    "open_kiosk": ("Ouvrir en mode kiosque", "Open in kiosk mode"),
    "reopen_projector": ("Rouvrir l'écran projecteur", "Reopen the projector screen"),
    "no_external_screen": ("Aucun écran externe détecté.", "No external screen detected."),
    "update_available": ("Mise à jour disponible ({version}) — Télécharger", "Update available ({version}) — Download"),
    "update_none": ("Aucune mise à jour disponible (cliquer pour vérifier)", "No update available (click to check)"),
    "update_notice_title": ("Bobine — Mise à jour disponible", "Bobine — Update available"),
    "update_notice": ("La version {version} est disponible.", "Version {version} is available."),
    "restart": ("Redémarrer", "Restart"),
    "quit": ("Quitter", "Quit"),
    "port_fallback_title": ("Bobine — port de repli", "Bobine — fallback port"),
    "port_fallback": (
        "Le port {preferred} est occupé : Bobine écoute sur le port {port}. Autres appareils : http://<adresse>:{port}.",
        "Port {preferred} is in use: Bobine listens on port {port}. Other devices: http://<address>:{port}.",
    ),
    "port_fallback_firewall": (
        " Si un pare-feu est actif, ouvrez ce port (firewalld : {default} seulement).",
        " If a firewall is active, open this port (firewalld: {default} only).",
    ),
    "update_done_title": ("Bobine — Mise à jour installée", "Bobine — Update installed"),
    "update_done": ("Mise à jour terminée avec succès.", "Update completed."),
    "update_failed_title": ("Bobine — Échec de la mise à jour", "Bobine — Update failed"),
    "update_failed": ("La mise à jour a échoué.", "The update failed."),
}


def text(language: str, key: str, **values: object) -> str:
    return TEXTS[key][LANGUAGES.index(language)].format(**values)


def french(key: str, **values: object) -> str:
    return text(DEFAULT_LANGUAGE, key, **values)


class Language:
    """Langue servie par le backend, relue de temps en temps ; la dernière connue tant qu'il ne répond pas."""

    def __init__(self, fetch_settings: Callable[[], dict | None], clock: Callable[[], float] = time.monotonic) -> None:
        self._fetch, self._clock = fetch_settings, clock
        self._lock = threading.Lock()
        self._language = DEFAULT_LANGUAGE
        self._fresh_until: float | None = None

    def current(self) -> str:
        with self._lock:
            if self._fresh_until is not None and self._clock() < self._fresh_until:
                return self._language
        try:
            settings, lifetime = self._fetch(), LANGUAGE_TTL_SECONDS
        except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException):
            settings, lifetime = None, LANGUAGE_RETRY_SECONDS
        served = settings.get("ui_language") if isinstance(settings, dict) else None
        with self._lock:
            if served in LANGUAGES:
                self._language = served
            self._fresh_until = self._clock() + lifetime
            return self._language

    def __call__(self, key: str, **values: object) -> str:
        return text(self.current(), key, **values)
