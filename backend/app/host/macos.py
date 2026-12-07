import subprocess
from pathlib import Path

from app.process.spawn import system_command

__all__ = ["KEY", "bundle_resources", "open_folder"]

KEY = "macos"


def open_folder(path: str) -> None:
    subprocess.Popen(system_command("open", path), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def bundle_resources(executable: Path) -> Path:
    return executable.parent.parent / "Resources"
