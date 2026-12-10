import platform
import sys
from pathlib import Path

from app.host.android_runtime import is_android

from . import android, linux, macos, windows

_SYSTEMS = {"Windows": "windows", "Darwin": "macos", "Linux": "linux"}


def _system() -> str:
    return _SYSTEMS.get(platform.system(), "other")


def install_root(source_dir: Path) -> Path:
    """Resource folder: next to the frozen executable (`Resources` of the macOS bundle), otherwise the backend folder."""
    if not getattr(sys, "frozen", False):
        return source_dir
    executable_dir = Path(sys.executable).resolve().parent
    return macos.bundle_root(executable_dir) if _system() == "macos" else executable_dir


def data_root(root_dir: Path) -> Path:
    """Data folder of the platform, otherwise the installation folder."""
    if is_android():
        return android.data_root() or root_dir
    system = _system()
    if system == "linux":
        return linux.data_root(root_dir) or root_dir
    implementation = {"windows": windows, "macos": macos}.get(system)
    return (implementation.data_root() if implementation else None) or root_dir


def internal_root() -> Path | None:
    """Internal storage of the application on Android (thumbnails, logs, database), absent elsewhere."""
    return android.internal_root() if is_android() else None


def global_config_path() -> Path:
    """Global configuration file of the platform, otherwise `/etc/bobine/config.toml`."""
    system = _system()
    if system == "linux" and is_android():
        system = "android"
    implementation = {"windows": windows, "macos": macos, "linux": linux, "android": android}.get(system)
    return (implementation.global_config_path() if implementation else None) or Path("/etc/bobine/config.toml")
