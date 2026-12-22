import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CHECK = ROOT / "scripts" / "ci" / "check-bundled-licenses.sh"
TEXTS = ("NOTICE.md", "Bobine-MIT.txt", "GPL-3.0.txt", "LGPL-2.1.txt", "LGPL-3.0.txt", "MPL-2.0.txt")


@pytest.fixture(scope="module")
def python_licenses():
    spec = importlib.util.spec_from_file_location("python_licenses", ROOT / "packaging" / "licenses" / "python_licenses.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def bundle(tmp_path):
    folder = tmp_path / "frontend" / "out" / "licenses"
    folder.mkdir(parents=True)
    for name in TEXTS:
        (folder / name).write_text("text", encoding="utf-8")
    return tmp_path


def check(bundle):
    return subprocess.run(["bash", str(CHECK), str(bundle)], capture_output=True, text=True, timeout=30)


def test_every_desktop_bundle_embeds_the_python_license_texts():
    for platform in ("linux", "windows", "macos"):
        text = (ROOT / "packaging" / platform / "bobine.spec").read_text(encoding="utf-8")
        assert "*python_licenses.datas()," in text, platform


def test_the_pinned_packages_give_their_license_texts(python_licenses):
    assert {"zeroconf", "fastapi", "pystray"} <= set(python_licenses.pinned())
    found = python_licenses.datas(["fastapi", "absent-package"])
    assert [target for _, target in found] == ["licenses/python/fastapi"]
    assert "MIT" in Path(found[0][0]).read_text(encoding="utf-8")


def test_a_complete_bundle_passes(bundle):
    assert check(bundle).returncode == 0


def test_a_missing_text_is_refused(bundle):
    (bundle / "frontend" / "out" / "licenses" / "GPL-3.0.txt").unlink()
    result = check(bundle)
    assert result.returncode == 1
    assert "GPL-3.0.txt" in result.stderr


def test_a_bundled_readline_is_refused(bundle):
    (bundle / "libreadline.so.8").write_bytes(b"")
    result = check(bundle)
    assert result.returncode == 1
    assert "Readline" in result.stderr


def test_the_linux_bundle_excludes_readline():
    text = (ROOT / "packaging" / "linux" / "bobine.spec").read_text(encoding="utf-8")
    assert '"readline"]' in text.split("runtime_excludes = ", 1)[1].split("\n", 1)[0]
