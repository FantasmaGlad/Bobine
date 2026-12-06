import os
import subprocess
from pathlib import Path

SUFFIX = ".exe"


def system_directories() -> tuple[str, ...]:
    system32 = Path(os.environ.get("SystemRoot", "C:\\Windows")) / "System32"
    return (str(system32), str(system32 / "WindowsPowerShell" / "v1.0"))


def hidden_console_kwargs() -> dict:
    return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def tied_to_parent_kwargs() -> dict:
    return hidden_console_kwargs()


def restrict_directory(path) -> None:
    return None
