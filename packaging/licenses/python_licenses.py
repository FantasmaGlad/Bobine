"""License texts of the pinned Python packages, bundled under licenses/python."""

from __future__ import annotations

import re
from importlib import metadata
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[2]
PIN = re.compile(r"^([A-Za-z0-9._-]+)==", re.M)
TEXT = re.compile(r"^(licen[cs]e|copying|notice)", re.I)


def pinned(constraints: Path = REPO_DIR / "backend" / "constraints-desktop.txt") -> list[str]:
    return sorted(set(PIN.findall(constraints.read_text(encoding="utf-8"))))


def datas(names: list[str] | None = None) -> list[tuple[str, str]]:
    found = []
    for name in pinned() if names is None else names:
        try:
            files = metadata.files(name) or []
        except metadata.PackageNotFoundError:
            continue
        found += [(str(file.locate()), f"licenses/python/{name}") for file in files if TEXT.match(file.name) and file.locate().is_file()]
    return found
