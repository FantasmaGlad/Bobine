import os
import socket
import sys

from . import posix, windows


def _platform():
    return posix if os.name == "posix" and sys.platform != "cygwin" else windows


def prepare_listen_socket(sock: socket.socket) -> None:
    """Options of a listen socket: address reuse under POSIX, where it does not allow two active listeners."""
    _platform().prepare_listen_socket(sock)
