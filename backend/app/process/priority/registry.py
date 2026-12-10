import os

from . import posix, windows
from .policy import shares_machine_with_browser


def _platform():
    return windows if os.name == "nt" else posix


def background_priority_popen_kwargs() -> dict:
    """`Popen` arguments that create the process at reduced priority (Windows)."""
    return _platform().popen_kwargs() if shares_machine_with_browser() else {}


def lower_process_priority(pid: int) -> None:
    """Reduce the priority of a process already started (`nice 10` under POSIX)."""
    if shares_machine_with_browser():
        _platform().lower(pid)
