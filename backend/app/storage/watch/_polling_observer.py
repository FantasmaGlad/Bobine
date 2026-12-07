"""Repli du profil Android pour la surveillance de dossier."""

import logging
import os
import threading

from app.utils import log_once

logger = logging.getLogger(__name__)


class _Event:
    def __init__(self, path: str, is_directory: bool):
        self.src_path = path
        self.dest_path = path
        self.is_directory = is_directory


class FileSystemEventHandler:
    """Classe de base — les sous-classes de watcher.py redéfinissent on_created/on_moved ; ces implémentations par défaut ne sont là que pour la parité d'API avec watchdog.events.FileSystemEventHandler."""

    def on_created(self, event):
        pass

    def on_moved(self, event):
        pass


class PollingObserver:
    """Remplace `watchdog.observers.Observer` : scrute chaque dossier surveillé à intervalle régulier plutôt que de recevoir des événements inotify."""

    POLL_INTERVAL_SECONDS = 2.0

    def __init__(self):
        self._watches: list[tuple[object, str]] = []
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def schedule(self, handler, path: str, recursive: bool = False):
        self._watches.append((handler, path))

    def start(self):
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()

    def join(self):
        if self._thread:
            self._thread.join()

    def _listing(self, path: str) -> set[str] | None:
        try:
            names = set(os.listdir(path))
        except OSError as exc:
            log_once.failure(logger, f"watch:{path}", "Dossier surveillé illisible, sauté : %s (%s)", path, exc)
            return None
        log_once.recovered(logger, f"watch:{path}", "Dossier surveillé de nouveau lisible : %s", path)
        return names

    def _run(self):
        seen: dict[str, set[str]] = {path: self._listing(path) or set() for _, path in self._watches}
        while not self._stop_event.is_set():
            for handler, path in self._watches:
                current = self._listing(path)
                if current is None:
                    continue
                for name in current - seen.get(path, set()):
                    full_path = os.path.join(path, name)
                    is_dir = os.path.isdir(full_path)
                    handler.on_created(_Event(full_path, is_dir))
                seen[path] = current
            self._stop_event.wait(self.POLL_INTERVAL_SECONDS)
