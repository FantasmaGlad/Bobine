import logging
import os
import shutil
import sys
from pathlib import Path

from . import linux, posix, windows

logger = logging.getLogger(__name__)

_resolved: dict[str, str] = {}


def _platform():
    if os.name == "nt":
        return windows
    return linux if sys.platform.startswith("linux") else posix


def executable_name(name: str) -> str:
    """Name of the executable file of a program on this platform."""
    return f"{name}{_platform().SUFFIX}"


def hidden_console_kwargs() -> dict:
    """`Popen` arguments that prevent a console from opening (Windows)."""
    return _platform().hidden_console_kwargs()


def tied_to_parent_kwargs() -> dict:
    """`Popen` arguments of a daemon that must stop with Bobine (parent death signal under Linux)."""
    return _platform().tied_to_parent_kwargs()


def restrict_directory(path) -> None:
    """Reserve a folder for the current user alone (POSIX)."""
    _platform().restrict_directory(path)


def system_binary(name: str) -> str | None:
    """Path of a system binary: known folders of the platform, otherwise the PATH, logged once."""
    if name in _resolved:
        return _resolved[name]
    filename = executable_name(name)
    found = next(
        (str(Path(directory) / filename) for directory in _platform().system_directories()
         if (Path(directory) / filename).is_file()),
        None,
    )
    if found is None:
        found = shutil.which(name)
        if found is not None:
            logger.info("%s missing from the system directories, taken from the PATH: %s", name, found)
    if found is not None:
        _resolved[name] = found
    return found


def system_command(name: str, *arguments: str) -> list[str]:
    """Command line of a system binary by its path; `FileNotFoundError` when it is absent."""
    path = system_binary(name)
    if path is None:
        raise FileNotFoundError(name)
    return [path, *arguments]
