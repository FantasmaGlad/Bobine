import itertools
import os
import queue
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from enum import IntEnum


class MediaPriority(IntEnum):
    IMPORT = 0
    RENDITION = 1
    BACKGROUND = 2


def light_lanes(cores: int | None = None) -> int:
    """Voies légères en plus de la voie lourde : la moitié des cœurs, de 1 à 4 (décision T11)."""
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

    def submit(self, priority: MediaPriority, fn, /, *args, **kwargs) -> Future:
        future: Future = Future()
        self._pending.put((int(priority), next(self._order), future, fn, args, kwargs))
        self._pool.submit(self._run_next)
        return future

    def _take(self) -> tuple | None:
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
            result = fn(*args, **kwargs)
        except BaseException as exc:
            future.set_exception(exc)
        else:
            future.set_result(result)
        finally:
            if priority == MediaPriority.BACKGROUND:
                self._background_done()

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
