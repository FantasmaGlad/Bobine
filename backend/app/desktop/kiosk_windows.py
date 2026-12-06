"""Fenêtres kiosque ouvertes par le plateau : un profil de navigateur jetable par session du plateau."""

from __future__ import annotations

import logging
import os
import re
import shutil
import tempfile
import time
from collections.abc import Callable

import psutil

from app.desktop.chromium import KIOSK_FLAGS

logger = logging.getLogger(__name__)

PROFILE_PREFIX = "bobine-kiosk-"
LOCK_NAMES = ("SingletonLock", "lockfile", "lock")
CLOSE_TIMEOUT_SECONDS = 5
REMOVAL_SECONDS = 2.0
REMOVAL_POLL_SECONDS = 0.05
STARTUP_GRACE_SECONDS = 60.0
_HOLDER_PID = re.compile(r"(\d+)$")


def kiosk_arguments(url: str, profile_dir: str) -> list[str]:
    return [f"--user-data-dir={profile_dir}", *KIOSK_FLAGS, url]


def _held(lock_path: str, pid_exists: Callable[[int], bool]) -> bool:
    if not os.path.lexists(lock_path):
        return False
    if not os.path.islink(lock_path):
        return True
    holder = _HOLDER_PID.search(os.readlink(lock_path))
    return holder is None or pid_exists(int(holder.group(1)))


def profile_in_use(profile_dir: str, pid_exists: Callable[[int], bool] = psutil.pid_exists) -> bool:
    """Vrai tant qu'un navigateur vivant tient le verrou du profil ; un verrou laissé par un processus mort ne compte pas."""
    return any(_held(os.path.join(profile_dir, name), pid_exists) for name in LOCK_NAMES)


def _age_seconds(path: str, now: float) -> float:
    try:
        return now - os.stat(path, follow_symlinks=False).st_mtime
    except OSError:
        return 0.0


def abandoned_profiles(temp_dir: str, now: float) -> list[str]:
    """Profils d'une session précédente : ni verrouillés, ni assez récents pour appartenir à un navigateur qui démarre."""
    try:
        names = sorted(os.listdir(temp_dir))
    except OSError as exc:
        logger.debug("Dossier temporaire illisible, aucun profil de kiosque retiré : %s", exc)
        return []
    candidates = [os.path.join(temp_dir, name) for name in names if name.startswith(PROFILE_PREFIX)]
    return [
        path for path in candidates
        if os.path.isdir(path) and not os.path.islink(path)
        and _age_seconds(path, now) >= STARTUP_GRACE_SECONDS and not profile_in_use(path)
    ]


class KioskWindows:
    """Ouvre les kiosques du plateau dans un profil créé à la première ouverture et retiré à l'arrêt."""

    def __init__(
        self,
        launcher: Callable[[str, list[str], str], object | None],
        profile_factory: Callable[[], str] = lambda: tempfile.mkdtemp(prefix=PROFILE_PREFIX),
        temp_dir: Callable[[], str] = tempfile.gettempdir,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._launcher = launcher
        self._profile_factory = profile_factory
        self._temp_dir = temp_dir
        self._clock = clock
        self._profile_dir: str | None = None
        self._processes: list = []
        self._launched_at: float | None = None

    def open(self, url: str) -> bool:
        try:
            profile_dir = self._profile()
            process = self._launcher(url, kiosk_arguments(url, profile_dir), profile_dir)
        except OSError as exc:
            logger.warning("Lancement du kiosque impossible : %s", exc)
            process = None
        if process is None:
            self._drop_unused_profile()
            return False
        self._processes.append(process)
        self._launched_at = self._clock()
        return True

    def close_all(self) -> None:
        processes, self._processes = self._processes, []
        profile_dir, self._profile_dir = self._profile_dir, None
        starting, self._launched_at = self._may_be_starting(), None
        stopped = [_stop(process) for process in processes]
        if profile_dir is None:
            return
        if any(stopped):
            _remove_unless_used(profile_dir, REMOVAL_SECONDS)
        elif starting or profile_in_use(profile_dir):
            logger.info("Profil de kiosque laissé à un navigateur encore ouvert, retiré à un prochain démarrage : %s", profile_dir)
        else:
            _remove_unless_used(profile_dir, 0.0)

    def remove_abandoned(self) -> None:
        for profile_dir in abandoned_profiles(self._temp_dir(), time.time()):
            if profile_dir != self._profile_dir:
                shutil.rmtree(profile_dir, ignore_errors=True)

    def _profile(self) -> str:
        if self._profile_dir is None or not os.path.isdir(self._profile_dir):
            self._profile_dir = self._profile_factory()
        return self._profile_dir

    def _drop_unused_profile(self) -> None:
        if self._profile_dir is None or self._launched_at is not None:
            return
        shutil.rmtree(self._profile_dir, ignore_errors=True)
        self._profile_dir = None

    def _may_be_starting(self) -> bool:
        return self._launched_at is not None and self._clock() - self._launched_at < STARTUP_GRACE_SECONDS


def _stop(process) -> bool:
    if process.poll() is not None:
        return False
    try:
        process.terminate()
        process.wait(timeout=CLOSE_TIMEOUT_SECONDS)
    except Exception as exc:
        logger.warning("Kiosque sourd à la demande d'arrêt, arrêt forcé : %s", exc)
        try:
            process.kill()
        except Exception as kill_error:
            logger.warning("Arrêt forcé du kiosque impossible : %s", kill_error)
            return False
    return True


def _remove_unless_used(profile_dir: str, patience_seconds: float) -> None:
    """Un navigateur arrêté écrit encore un instant dans son profil : la suppression se répète, bornée."""
    deadline = time.monotonic() + patience_seconds
    while True:
        if not profile_in_use(profile_dir):
            shutil.rmtree(profile_dir, ignore_errors=True)
        if not os.path.lexists(profile_dir):
            return
        if time.monotonic() >= deadline:
            logger.info("Profil de kiosque encore utilisé, retiré à un prochain démarrage du plateau : %s", profile_dir)
            return
        time.sleep(REMOVAL_POLL_SECONDS)
