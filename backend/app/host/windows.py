import os

from .other import bundle_resources

__all__ = ["KEY", "bundle_resources", "open_folder"]

KEY = "windows"


def open_folder(path: str) -> None:
    os.startfile(path)  # type: ignore[attr-defined]
