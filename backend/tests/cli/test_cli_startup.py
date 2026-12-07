import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]


def test_cli_help_does_not_load_the_server_settings():
    probe = "import sys, app.cli.parser; app.cli.parser.build_parser(); print(sorted(m for m in ('app.config', 'pydantic', 'sqlalchemy') if m in sys.modules))"
    result = subprocess.run([sys.executable, "-c", probe], cwd=BACKEND, capture_output=True, text=True, timeout=60, check=True)
    assert result.stdout.strip() == "[]"


def test_cli_version_reads_the_version_file():
    expected = (BACKEND.parent / "VERSION").read_text(encoding="utf-8").strip()
    result = subprocess.run([sys.executable, "-m", "app.cli", "--version"], cwd=BACKEND, capture_output=True, text=True, timeout=60, check=True)
    assert result.stdout.strip() == f"bobine {expected}"
