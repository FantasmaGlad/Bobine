"""A repeated fallback is logged at its first failure, then once when it returns to normal."""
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
