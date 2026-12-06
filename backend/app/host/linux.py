import subprocess

from app.process.spawn import system_command

from .other import KEY, bundle_resources, prepare_console

__all__ = ["KEY", "bundle_resources", "open_folder", "prepare_console"]


def open_folder(path: str) -> None:
    subprocess.Popen(system_command("xdg-open", path), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
