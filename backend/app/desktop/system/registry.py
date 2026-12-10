import platform
from types import ModuleType

from . import linux, macos, other, windows

_BY_NAME = {"Linux": linux, "Windows": windows, "Darwin": macos}


def system_name() -> str:
    return platform.system()


def for_name(name: str) -> ModuleType:
    """Desktop implementation for a `platform.system()` name; no-op fallback for an unknown system."""
    return _BY_NAME.get(name, other)


def current() -> ModuleType:
    return for_name(system_name())
