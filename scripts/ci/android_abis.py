#!/usr/bin/env python3
"""List the Android ABIs of the given flavors, read from android/toolchain.json."""
import argparse
import json
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "android/toolchain.json"
KNOWN = ("armeabi-v7a", "arm64-v8a", "x86_64")
SHIPPED = ("mobile", "tv")


def read_abis(path: Path = DEFAULT_CONFIG) -> dict[str, list[str]]:
    abis = json.loads(path.read_text(encoding="utf-8"))["abis"]
    for flavor in (*SHIPPED, "emulator"):
        names = abis.get(flavor)
        if not isinstance(names, list) or not names or len(set(names)) != len(names):
            raise ValueError(f"Invalid ABI list for {flavor}")
        unknown = [name for name in names if name not in KNOWN]
        if unknown:
            raise ValueError(f"Unknown ABI for {flavor}: {unknown}")
    return abis


def abis_of(flavors, path: Path = DEFAULT_CONFIG) -> list[str]:
    abis = read_abis(path)
    selected = {name for flavor in flavors for name in abis[flavor]}
    return [name for name in KNOWN if name in selected]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("flavors", nargs="*")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    try:
        print("\n".join(abis_of(args.flavors or SHIPPED, args.config)))
    except (KeyError, OSError, ValueError) as exc:
        raise SystemExit(f"Android ABI registry unusable: {exc}") from exc


if __name__ == "__main__":
    main()
