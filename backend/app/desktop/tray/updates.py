"""Mises à jour vues du plateau : vérification périodique, état, notifications."""

from __future__ import annotations

import json
import logging
import threading
import time
import urllib.request
import webbrowser
from collections.abc import Callable
from urllib.parse import urlsplit

import pystray

from app.desktop import system
from app.utils import log_once
from app.network.port import DEFAULT_PORT, read_runtime

from . import actions
from .icon import _detect_current_channel, _load_icon_image
from .notify.notices import Notices
from .supervisor import is_backend_running
from .texts import Language
from .urls import UPDATE_POLL_INTERVAL_SECONDS, UPDATE_STATUS_POLL_INTERVAL_SECONDS, _updates_check_url, _updates_status_url

logger = logging.getLogger(__name__)


_update_lock = threading.Lock()


_update_state: dict = {"has_update": False, "latest_version": None, "download_url": None}


def _check_for_update_once(announce: Callable[[str], None] | None = None) -> None:
    try:
        req = urllib.request.Request(_updates_check_url(), headers={"User-Agent": "BobineTray"})
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        with _update_lock:
            known = _update_state["latest_version"] if _update_state["has_update"] else None
            _update_state["has_update"] = bool(data.get("has_update"))
            _update_state["latest_version"] = data.get("latest_version")
            _update_state["download_url"] = data.get("download_url") or data.get("html_url")
        if _update_state["has_update"]:
            logger.info(f"Mise à jour disponible : {_update_state['latest_version']}")
            if announce is not None and _update_state["latest_version"] != known:
                announce(_update_state["latest_version"])
    except Exception as e:
        logger.info(f"Vérification de mise à jour indisponible : {e}")


def _notify_best_effort(icon: "pystray.Icon", title: str, message: str) -> None:
    try:
        icon.notify(message, title)
    except Exception as e:
        logger.debug(f"Notification native indisponible ({title!r}) : {e}")


def _notify_if_enabled(icon: "pystray.Icon", notices: Notices, notice_id: str, title: str, message: str) -> None:
    if notices.enabled(notice_id):
        _notify_best_effort(icon, title, message)
    else:
        logger.info("Notification désactivée, non montrée : %s", notice_id)


def _update_poll_loop(icon: "pystray.Icon", say: Language, notices: Notices) -> None:
    def announce(version: str) -> None:
        _notify_if_enabled(icon, notices, "update_available", say("update_notice_title"), say("update_notice", version=version))

    deadline = time.time() + 30.0
    while time.time() < deadline and not is_backend_running():
        time.sleep(0.5)
    while True:
        _check_for_update_once(announce)
        time.sleep(UPDATE_POLL_INTERVAL_SECONDS)


def _port_fallback_notice(icon: "pystray.Icon", say: Language, notices: Notices, wait_seconds: float = 120.0) -> None:
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        info = read_runtime()
        if info:
            if info.get("fallback"):
                port, preferred = info["port"], info.get("preferred", DEFAULT_PORT)
                logger.warning("Backend sur le port de repli %s (port %s occupé)", port, preferred)
                _notify_if_enabled(
                    icon, notices, "port_fallback",
                    say("port_fallback_title"),
                    say("port_fallback", preferred=preferred, port=port)
                    + (say("port_fallback_firewall", default=DEFAULT_PORT) if system.current().FIREWALL_HINT else ""),
                )
            return
        time.sleep(1.0)


def _update_status_poll_loop(icon: "pystray.Icon", say: Language, notices: Notices) -> None:
    last_notified_started_at = None
    current_channel = _detect_current_channel()
    while True:
        time.sleep(UPDATE_STATUS_POLL_INTERVAL_SECONDS)
        detected_channel = _detect_current_channel()
        if detected_channel != current_channel:
            current_channel = detected_channel
            try:
                icon.icon = _load_icon_image(detected_channel)
            except Exception as e:
                logger.debug(f"Mise à jour icône tray ({detected_channel}): {e}")

        try:
            req = urllib.request.Request(_updates_status_url(), headers={"User-Agent": "BobineTray"})
            with urllib.request.urlopen(req, timeout=4) as resp:
                status = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            log_once.failure(logger, "tray:updates", "État des mises à jour illisible depuis le plateau : %s", exc)
            continue
        log_once.recovered(logger, "tray:updates", "État des mises à jour de nouveau lisible depuis le plateau")

        step = status.get("step")
        started_at = status.get("started_at")
        if not actions.should_notify_update_outcome(status, last_notified_started_at):
            if step in ("done", "failed"):
                last_notified_started_at = started_at
            continue
        last_notified_started_at = started_at

        if step == "done":
            _notify_if_enabled(icon, notices, "update_installed", say("update_done_title"), status.get("message") or say("update_done"))
        else:
            _notify_if_enabled(icon, notices, "update_failed", say("update_failed_title"),
                               status.get("error") or status.get("message") or say("update_failed"))


def _on_check_update(icon, item) -> None:
    with _update_lock:
        has_update, download_url = _update_state["has_update"], _update_state["download_url"]
    if has_update and download_url and urlsplit(download_url).scheme in ("http", "https"):
        webbrowser.open(download_url)
    else:
        if has_update and download_url:
            logger.warning("Adresse de mise à jour refusée (schéma non web) : %s", download_url)
        threading.Thread(target=_check_for_update_once, daemon=True, name="bobine-tray-update-check-now").start()


def _update_text(say: Language) -> str:
    with _update_lock:
        has_update, version = _update_state["has_update"], _update_state["latest_version"]
    return say("update_available", version=version) if has_update else say("update_none")
