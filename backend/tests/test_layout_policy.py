import subprocess
from collections import Counter
from pathlib import Path, PurePosixPath

BACKEND = Path(__file__).resolve().parents[1]
MAX_FILES_PER_FOLDER = 12
UTILS = {"_pydantic_compat.py", "executors.py", "launch_agent.py", "log_once.py", "uid.py"}
PENDING = {
    "app/api": 14,
    "app/api/routes": 20,
    "app/api/routes/playback": 13,
    "app/cli": 14,
    "app/cli/specs": 24,
    "app/desktop": 18,
    "app/devices": 13,
    "app/playback": 13,
    "app/radio": 14,
    "app/storage": 14,
    "app/storage/formatting": 13,
    "tests": 137,
}


def _tracked() -> list[PurePosixPath]:
    listing = subprocess.run(["git", "ls-files", "app", "tests"], cwd=BACKEND, capture_output=True, text=True, check=True)
    return [PurePosixPath(name) for name in listing.stdout.split("\n") if name]


def test_folders_stay_small():
    sizes = Counter(str(path.parent) for path in _tracked())
    crowded = {folder: count for folder, count in sizes.items() if count > MAX_FILES_PER_FOLDER}
    assert crowded == PENDING, "ranger par thème dans un sous-dossier ; baisser ou retirer de PENDING ce qui a été rangé"


def test_utils_only_holds_helpers_without_a_domain():
    found = {path.name for path in _tracked() if str(path.parent) == "app/utils"}
    assert found == UTILS, "un module qui a un domaine va dans le paquet de ce domaine"
