#!/usr/bin/env python3
"""Refuse a merged Google Play manifest that declares a permission or component reserved to direct installs."""
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

ANDROID = "{http://schemas.android.com/apk/res/android}"
FORBIDDEN_PERMISSIONS = {
    "android.permission.REQUEST_INSTALL_PACKAGES",
    "android.permission.WRITE_SECURE_SETTINGS",
}
FORBIDDEN_RECEIVER_PERMISSIONS = {"android.permission.BIND_DEVICE_ADMIN"}


def problems(manifest: Path) -> list[str]:
    root = ElementTree.parse(manifest).getroot()
    found = []
    for element in root.iter("uses-permission"):
        name = element.get(ANDROID + "name")
        if name in FORBIDDEN_PERMISSIONS:
            found.append(f"permission {name}")
    for element in root.iter("receiver"):
        if element.get(ANDROID + "permission") in FORBIDDEN_RECEIVER_PERMISSIONS:
            found.append(f"receiver {element.get(ANDROID + 'name')} ({element.get(ANDROID + 'permission')})")
    return found


def main(paths: list[str]) -> int:
    if not paths:
        print(__doc__, file=sys.stderr)
        return 2
    failed = False
    for path in map(Path, paths):
        found = problems(path)
        for item in found:
            print(f"{path}: {item} interdit dans la variante Google Play", file=sys.stderr)
        failed = failed or bool(found)
        if not found:
            print(f"{path}: aucune permission ni composant réservé à l'installation directe")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
