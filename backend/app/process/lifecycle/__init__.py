"""Process lifecycle: presence of a PID, clean stop on a signal."""
from .registry import install_termination_handler, pid_alive

__all__ = ["install_termination_handler", "pid_alive"]
