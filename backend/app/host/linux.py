import subprocess

from app.process.spawn import system_command

from .other import KEY, bundle_resources

__all__ = ["KEY", "bundle_resources", "open_folder"]


def open_folder(path: str) -> None:
    subprocess.Popen(system_command("xdg-open", path), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
