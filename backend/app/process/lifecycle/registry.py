import os

from . import posix, windows


def _platform():
    return windows if os.name == "nt" else posix


def pid_alive(pid: int) -> bool:
    """True when a process with this PID still exists."""
    if pid <= 0:
        return False
    return _platform().pid_alive(pid)


def install_termination_handler(handler) -> None:
    """Call `handler` on SIGTERM where this signal exists (POSIX); call from the main thread."""
    _platform().install_termination_handler(handler)
