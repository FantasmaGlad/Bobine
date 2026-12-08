import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

import re
from pathlib import Path

from starlette.routing import Mount

from app.main import app

SOURCES = Path(__file__).resolve().parents[3] / "frontend" / "src"
CALL = re.compile(r"\b(getApiUrl|useApiList|sendJson|fetchJson)\(\s*([\"'`])(.*?)\2(?:\s*,\s*[\"']([A-Z]+)[\"'])?", re.S)
PLACEHOLDER = re.compile(r"\$\{[^}]*\}")


def _calls() -> list[tuple[str, str | None, str]]:
    found = []
    for path in SOURCES.rglob("*.ts*"):
        for match in CALL.finditer(path.read_text(encoding="utf-8")):
            target = PLACEHOLDER.sub("{}", match.group(3)).split("?")[0]
            if target.startswith("/"):
                found.append((target, match.group(4), str(path.relative_to(SOURCES))))
    return found


def _segment(part: str) -> str:
    return "[^/]+" if part == "{}" else re.escape(part).replace(r"\{\}", ".*")


def _pattern(target: str) -> re.Pattern:
    parts = target.strip("/").split("/")
    tail = ".*" if parts[-1].endswith("{}") and parts[-1] != "{}" else ""
    return re.compile("^/api/" + "/".join(_segment(p) for p in parts) + tail + "$")


def _routes() -> dict[str, set[str]]:
    routes: dict[str, set[str]] = {}
    for path, operations in app.openapi()["paths"].items():
        routes.setdefault(re.sub(r"\{[^}]+\}", "x", path), set()).update(m.upper() for m in operations)
    return routes


def _mounts() -> tuple[str, ...]:
    return tuple(route.path + "/" for route in app.routes if isinstance(route, Mount) and route.path.startswith("/api/"))


def test_the_scan_sees_calls_of_every_helper():
    calls = {(target, method) for target, method, _ in _calls()}
    assert ("/media/names", None) in calls
    assert ("/radio/tracks/{}", "DELETE") in calls
    assert ("/settings", None) in calls


def test_every_api_path_of_the_interface_exists_with_its_method():
    routes, mounts = _routes(), _mounts()
    missing = []
    for target, method, source in _calls():
        if f"/api{target}".startswith(mounts) and method in (None, "GET"):
            continue
        pattern = _pattern(target)
        methods = set().union(*(found for path, found in routes.items() if pattern.match(path)))
        if not methods or (method and method not in methods):
            missing.append(f"{method or 'GET'} {target} ({source})")
    assert not missing, "Appels de l'interface sans route de l'API :\n  " + "\n  ".join(sorted(missing))
