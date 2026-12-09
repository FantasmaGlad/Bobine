import threading

from app.utils.executors import MediaPriority, media_executor


def test_reset_waits_for_running_media_work(own_database):
    started, release = threading.Event(), threading.Event()

    def work() -> None:
        started.set()
        release.wait()

    running = media_executor.submit(MediaPriority.BACKGROUND, work)
    assert started.wait(5)
    reset = threading.Thread(target=own_database)
    reset.start()
    try:
        reset.join(0.5)
        assert reset.is_alive()
    finally:
        release.set()
        reset.join()
        running.result()


def test_reset_waits_for_queued_media_work(own_database):
    first, second = threading.Event(), threading.Event()
    running = media_executor.submit(MediaPriority.BACKGROUND, first.wait)
    queued = media_executor.submit(MediaPriority.BACKGROUND, second.wait)
    reset = threading.Thread(target=own_database)
    reset.start()
    try:
        first.set()
        running.result()
        reset.join(0.5)
        assert reset.is_alive()
    finally:
        first.set()
        second.set()
        reset.join()
        queued.result()
