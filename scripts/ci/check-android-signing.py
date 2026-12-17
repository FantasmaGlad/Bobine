#!/usr/bin/env python3
"""Fail unless the four Android signing secrets are set."""
import os

NAMES = ("ANDROID_KEYSTORE_BASE64", "ANDROID_KEYSTORE_PASSWORD", "ANDROID_KEY_ALIAS", "ANDROID_KEY_PASSWORD")


def configured(environment):
    present = [name for name in NAMES if environment.get(name, "").strip()]
    if len(present) == len(NAMES):
        return True
    missing = ", ".join(name for name in NAMES if name not in present)
    raise ValueError(f"Android signing configuration is incomplete; missing: {missing}")


def main():
    try:
        configured(os.environ)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    print("Android signing secrets: all four set.")


if __name__ == "__main__":
    main()
