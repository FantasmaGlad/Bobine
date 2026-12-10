"""Interface language: one static export per language, the one of the stored language is served."""
from __future__ import annotations

from pathlib import Path

from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

LANGUAGES = ("fr", "en")
DEFAULT_LANGUAGE = "fr"

_served: str = DEFAULT_LANGUAGE


def served() -> str:
    """Language of the export served since the process started."""
    return _served


def set_served(language: str | None) -> str:
    global _served
    _served = language if language in LANGUAGES else DEFAULT_LANGUAGE
    return _served


def build_dir(root: Path, language: str) -> Path:
    """Folder of the export of `language`; failing that, the root (single export of an earlier version)."""
    for name in (language, *(other for other in LANGUAGES if other != language)):
        if (root / name / "index.html").exists():
            return root / name
    return root


SHARED_DIR = "_shared"


class LanguageFrontend:
    """Serve the frontend of the startup language; each export has its own `StaticFiles`."""

    def __init__(self, root: Path, factory: type[StaticFiles]) -> None:
        self.root = root
        self.apps: dict[str, ASGIApp] = {}
        shared = root / SHARED_DIR
        for language in LANGUAGES:
            app = factory(directory=str(build_dir(root, language)), html=True)
            if shared.is_dir():
                app.all_directories.append(shared)  # type: ignore[attr-defined]
            self.apps[language] = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self.apps[served()](scope, receive, send)
