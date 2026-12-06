import ast
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[1] / "app"
REPO_DIR = APP_DIR.parents[1]
EXCLUDED = "app.desktop"


def _imports(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


@pytest.mark.parametrize("platform", ["macos", "windows"])
def test_backend_binary_is_built_without_the_desktop_package(platform):
    spec = (REPO_DIR / "packaging" / platform / "bobine.spec").read_text(encoding="utf-8")
    backend = spec.split("backend_analysis = Analysis(", 1)[1].split("Analysis(", 1)[0]

    assert f'"{EXCLUDED}"' in backend


def test_no_backend_module_imports_the_desktop_package():
    offenders = sorted(
        str(path.relative_to(APP_DIR))
        for path in APP_DIR.rglob("*.py")
        if "desktop" not in path.relative_to(APP_DIR).parts[:1]
        and any(name == EXCLUDED or name.startswith(f"{EXCLUDED}.") for name in _imports(path))
    )

    assert offenders == []
