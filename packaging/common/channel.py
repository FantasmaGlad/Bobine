"""Build channel and icons per channel, read from the registry backend/app/release_channel.py.

  channel.py channel-of-version <version>   channel of a version
  channel.py package-fields <version>       version fields of the packages
  channel.py is-channel <name>              code 0 when it is a channel
  channel.py is-rolling <name>              code 0 when the channel is rolling
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
from functools import lru_cache
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=None)
def _registry(repo_dir: str):
    path = Path(repo_dir) / "backend" / "app" / "release_channel.py"
    spec = importlib.util.spec_from_file_location("bobine_release_channel", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def channels(repo_dir: Path = REPO_DIR) -> tuple[str, ...]:
    return _registry(str(repo_dir)).CHANNEL_IDS


def channel_of_version(version: str, repo_dir: Path = REPO_DIR) -> str:
    return _registry(str(repo_dir)).build_channel_of_version(version)


def build_channel(repo_dir: Path = REPO_DIR) -> str:
    """Channel of the current build, read from the VERSION file (CI appends the suffix before PyInstaller)."""
    registry = _registry(str(repo_dir))
    version_file = Path(repo_dir) / "VERSION"
    if not version_file.exists():
        return registry.DEFAULT_CHANNEL
    return registry.build_channel_of_version(version_file.read_text(encoding="utf-8").strip())


def runtime_icon_datas(repo_dir: Path = REPO_DIR) -> list[tuple[str, str]]:
    """Icons bundled flat next to the executable (or in Contents/Resources on macOS): the system tray picks one from the current channel (backend/app/desktop/channel_icon.py)."""
    images = Path(repo_dir) / "Assets" / "Images"
    names = ["logo_bobine_icon.png"] + [f"logo_bobine_icon_{channel}.png" for channel in channels(repo_dir)]
    missing = [name for name in names if not (images / name).exists()]
    if missing:
        raise FileNotFoundError(
            f"Icons missing from Assets/Images: {', '.join(missing)}: run scripts/generators/generate_channel_icons.py"
        )
    return [(str(images / name), ".") for name in names]


def stage_icon(source: Path, work_dir: Path, fixed_name: str) -> str:
    """Copies `source` under a fixed name into `work_dir` and returns the copied path."""
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    destination = work_dir / fixed_name
    shutil.copyfile(source, destination)
    return str(destination)


def _main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "channel-of-version":
        print(channel_of_version(argv[2]))
        return 0
    if len(argv) == 3 and argv[1] == "package-fields":
        try:
            parsed = _registry(str(REPO_DIR)).parse_package_version(argv[2])
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(parsed.base, parsed.channel, parsed.build or "0", parsed.rpm_release, parsed.arch_version)
        return 0
    if len(argv) == 3 and argv[1] == "is-channel":
        return 0 if _registry(str(REPO_DIR)).normalize(argv[2]) == argv[2] else 1
    if len(argv) == 3 and argv[1] == "is-rolling":
        return 0 if argv[2] in _registry(str(REPO_DIR)).ROLLING_CHANNEL_IDS else 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
