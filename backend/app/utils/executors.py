import itertools
import os
import queue
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from enum import IntEnum
from functools import partial


class MediaPriority(IntEnum):
    IMPORT = 0
    RENDITION = 1
    BACKGROUND = 2


class MediaWorkRunning(RuntimeError):
    """Le pool média travaille ou est déjà suspendu : il ne peut pas l'être maintenant."""


def light_lanes(cores: int | None = None) -> int:
    """Voies légères en plus de la voie lourde : la moitié des cœurs, de 1 à 4."""
    return max(1, min(4, (cores or os.cpu_count() or 1) // 2))


class MediaExecutor:
    """Pool des travaux médias servis par priorité : une voie lourde (`heavy_lane`), une seule tâche de fond à la fois."""

    def __init__(self, workers: int) -> None:
        self.max_workers = workers
        self.heavy_lane = threading.BoundedSemaphore(1)
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="media")
        self._pending: queue.PriorityQueue = queue.PriorityQueue()
        self._order = itertools.count()
        self._background_lock = threading.Lock()
        self._background_running = False
        self._deferred: list[tuple] = []
        self._gate = threading.Lock()
        self._running = 0
        self._suspended = False

    def submit(self, priority: MediaPriority, fn, /, *args, **kwargs) -> Future:
        future: Future = Future()
        self._pending.put((int(priority), next(self._order), future, fn, args, kwargs))
        self._pool.submit(self._run_next)
        return future

    def _take(self) -> tuple | None:
        with self._gate:
            if self._suspended:
                return None
            item = self._next_runnable()
            if item is not None:
                self._running += 1
            return item

    def _next_runnable(self) -> tuple | None:
        while True:
            try:
                item = self._pending.get_nowait()
            except queue.Empty:
                return None
            if item[0] == MediaPriority.BACKGROUND:
                with self._background_lock:
                    if self._background_running:
                        self._deferred.append(item)
                        continue
                    self._background_running = True
            if item[2].set_running_or_notify_cancel():
                return item
            if item[0] == MediaPriority.BACKGROUND:
                self._background_done()

    def _background_done(self) -> None:
        with self._background_lock:
            self._background_running = False
            deferred, self._deferred = self._deferred, []
        for item in deferred:
            self._pending.put(item)
            self._pool.submit(self._run_next)

    def _run_next(self) -> None:
        item = self._take()
        if item is None:
            return
        priority, _, future, fn, args, kwargs = item
        try:
            settle = partial(future.set_result, fn(*args, **kwargs))
        except BaseException as exc:
            settle = partial(future.set_exception, exc)
        if priority == MediaPriority.BACKGROUND:
            self._background_done()
        with self._gate:
            self._running -= 1
        settle()

    @contextmanager
    def suspended(self):
        """Bloc sans travail média : `MediaWorkRunning` si une tâche tourne ou attend, puis aucune ne démarre avant la sortie."""
        with self._gate:
            if self._suspended or self._running or not self._pending.empty():
                raise MediaWorkRunning
            self._suspended = True
        try:
            yield
        finally:
            with self._gate:
                self._suspended = False
                waiting = self._pending.qsize()
            for _ in range(waiting):
                self._pool.submit(self._run_next)

    def state(self) -> dict:
        threads = getattr(self._pool, "_threads", None) or set()
        return {
            "max_workers": self.max_workers,
            "heavy_lanes": 1,
            "background_lanes": 1,
            "threads_started": len(threads),
            "threads_alive": sum(1 for t in threads if t.is_alive()),
            "queued": self._pending.qsize(),
            "shutdown": bool(getattr(self._pool, "_shutdown", False)),
        }


media_executor = MediaExecutor(1 + light_lanes())

io_executor = ThreadPoolExecutor(max_workers=2)
