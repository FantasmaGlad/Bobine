import os
import platform
import sys
from pathlib import Path
from types import ModuleType

from app.host.android_runtime import is_android

from . import linux, macos, other, windows


def platform_id() -> str:
    """Raw identifier of the system (`sys.platform`), for tables indexed by system."""
    return sys.platform


def _current() -> ModuleType:
    if sys.platform.startswith("linux"):
        return linux
    if sys.platform == "darwin":
        return macos
    if sys.platform.startswith("win"):
        return windows
    return other


def os_key() -> str:
    """`android`, `macos`, `windows` or `linux`, the key of the help messages."""
    return "android" if is_android() else _current().KEY


def display_name() -> str:
    return "Android" if is_android() else platform.system()


def open_folder(path: str) -> None:
    """Open a folder in the desktop file manager; no effect on an unknown system."""
    _current().open_folder(path)


def bundle_resources(executable: Path) -> Path:
    """Resource folder of a frozen application (`Contents/Resources` of a macOS bundle)."""
    return _current().bundle_resources(executable)


def opens_folders() -> bool:
    return not is_android()


def runs_kiosk_process() -> bool:
    return not is_android()


def media_read_block_size() -> int:
    return 1024 * 1024 if is_android() else 8192 * 16


def frontend_directory(backend_dir: Path) -> Path:
    """Folder of the exported frontend: embedded on Android, in the resources of a frozen application, otherwise in the repository."""
    if is_android():
        return backend_dir / "frontend_out"
    if getattr(sys, "frozen", False):
        return bundle_resources(Path(sys.executable).resolve()) / "frontend" / "out"
    return backend_dir.parent / "frontend" / "out"


def rejects_windows_names() -> bool:
    return os.name == "nt"
