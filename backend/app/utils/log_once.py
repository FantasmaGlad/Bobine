"""Un repli répété se journalise à son premier échec, puis une fois à son retour à la normale."""
import logging
import threading

_failing: set[str] = set()
_lock = threading.Lock()


def failure(logger: logging.Logger, key: str, message: str, *args: object) -> None:
    with _lock:
        first = key not in _failing
        _failing.add(key)
    if first:
        logger.warning(message, *args)


def recovered(logger: logging.Logger, key: str, message: str, *args: object) -> None:
    with _lock:
        was_failing = key in _failing
        _failing.discard(key)
    if was_failing:
        logger.info(message, *args)
