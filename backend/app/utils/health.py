"""Sonde de santé de `/api/health`."""
import logging

import psutil

from app.utils import log_once

logger = logging.getLogger(__name__)

KIOSK_PROCESS_NAMES = ("chromium", "chromium-browser", "chrome", "msedge", "google chrome")


def kiosk_process_alive() -> str:
    """Présence d'un processus de navigateur kiosque sur la machine (le backend tourne sur le même hôte)."""
    try:
        for proc in psutil.process_iter(["name"]):
            proc_name = (proc.info.get("name") or "").lower()
            if any(proc_name.startswith(name) for name in KIOSK_PROCESS_NAMES):
                log_once.recovered(logger, "health:kiosk", "Liste des processus de nouveau lisible")
                return "ok"
    except Exception as exc:
        log_once.failure(logger, "health:kiosk", "Liste des processus illisible, état du kiosque inconnu : %s", exc)
        return "unknown"
    log_once.recovered(logger, "health:kiosk", "Liste des processus de nouveau lisible")
    return "down"
