import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

from app.devices import android

REPO = Path(__file__).resolve().parents[3]
GENERATOR = REPO / "scripts" / "generators" / "export_android_contract.py"


def test_generated_android_contract_is_up_to_date():
    result = subprocess.run([sys.executable, str(GENERATOR), "--check"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


NAMED_CLASS = re.compile(r'"(com\.bobine\.app(?:\.[a-z]+)*\.[A-Z]\w*)"')
DECLARED_CLASS = re.compile(r"^(?:\w+ )*(?:class|object|interface) (\w+)", re.MULTILINE)
GENERATED_CLASSES = {"com.bobine.app.BuildConfig"}


def _declared_classes() -> set[str]:
    declared = set()
    for path in (REPO / "android" / "app" / "src").rglob("*.kt"):
        text = path.read_text(encoding="utf-8")
        package = re.search(r"^package ([\w.]+)$", text, re.MULTILINE).group(1)
        declared.update(f"{package}.{name}" for name in DECLARED_CLASS.findall(text))
    return declared


def test_every_class_named_by_string_is_declared():
    sources = [*(REPO / "backend" / "app").rglob("*.py"), *(REPO / "android" / "app" / "src" / "main").rglob("*.kt"), *(REPO / "android" / "app" / "src" / "main").rglob("*.py")]
    named = {name for path in sources for name in NAMED_CLASS.findall(path.read_text(encoding="utf-8"))}
    named -= GENERATED_CLASSES
    assert named
    assert named - _declared_classes() == set()


def test_the_device_bridges_load_declared_classes(monkeypatch):
    asked = []

    def jclass(name):
        asked.append(name)
        return SimpleNamespace(INSTANCE=object())

    java = ModuleType("java")
    java.jclass = jclass
    python = ModuleType("com.chaquo.python")
    python.Python = SimpleNamespace(getPlatform=lambda: SimpleNamespace(getApplication=object))
    for name, module in (("java", java), ("com", ModuleType("com")), ("com.chaquo", ModuleType("com.chaquo")), ("com.chaquo.python", python)):
        monkeypatch.setitem(sys.modules, name, module)

    bridges, _ = android._default_bridges()

    assert set(bridges) == set(android.BRIDGES)
    assert set(asked) - _declared_classes() == set()
