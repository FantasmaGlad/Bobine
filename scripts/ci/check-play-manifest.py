#!/usr/bin/env python3
"""Refuse a merged Google Play manifest that declares the permission to install other packages."""
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

ANDROID = "{http://schemas.android.com/apk/res/android}"
FORBIDDEN_PERMISSIONS = {"android.permission.REQUEST_INSTALL_PACKAGES"}


def problems(manifest: Path) -> list[str]:
    root = ElementTree.parse(manifest).getroot()
    found = []
    for element in root.iter("uses-permission"):
        name = element.get(ANDROID + "name")
        if name in FORBIDDEN_PERMISSIONS:
            found.append(f"permission {name}")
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
            print(f"{path}: aucune permission d'installer d'autres paquets")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
