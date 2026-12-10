#!/usr/bin/env python3
"""Validity period (ValidFor) of the suites of the APT repository and check of the remaining margin.

  apt-validity.py apply <conf/distributions>       sets the period of each suite
  apt-validity.py check <debian folder> [days]     verifies the signature and the Valid-Until margin (14 days by default)
"""
import email.utils
import pathlib
import subprocess
import sys
import time

DEFAULT_VALIDITY = "365d"
VALIDITY = {"canary": "30d"}
DEFAULT_MIN_DAYS = 14


def apply_policy(text):
    """Returns the content of conf/distributions with the period of each suite set."""
    blocks = []
    for block in text.strip().split("\n\n"):
        lines = [line for line in block.splitlines() if not line.startswith("ValidFor:")]
        codename = next((line.split(":", 1)[1].strip() for line in lines if line.startswith("Codename:")), "")
        lines.append("ValidFor: " + VALIDITY.get(codename, DEFAULT_VALIDITY))
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def apply(path):
    config = pathlib.Path(path)
    config.write_text(apply_policy(config.read_text()))


def valid_until(clear_text):
    for line in clear_text.splitlines():
        if line.startswith("Valid-Until:"):
            return email.utils.parsedate_to_datetime(line.split(":", 1)[1].strip()).timestamp()
    return None


def check(debian_dir, min_days=DEFAULT_MIN_DAYS):
    """Each suite must carry a valid signature and a Valid-Until at least min_days days away."""
    problems = []
    for release in sorted(pathlib.Path(debian_dir, "dists").glob("*/InRelease")):
        suite = release.parent.name
        signed = subprocess.run(["gpg", "--batch", "--decrypt", str(release)], capture_output=True, text=True, timeout=60)
        if signed.returncode != 0:
            problems.append(f"{suite}: invalid signature")
            continue
        expires = valid_until(signed.stdout)
        if expires is None:
            problems.append(f"{suite}: no Valid-Until")
            continue
        margin = (expires - time.time()) / 86400
        print(f"{suite}: Valid-Until in {margin:.1f} days")
        if margin < min_days:
            problems.append(f"{suite}: {margin:.1f} days of margin, {min_days} required")
    if not problems and not list(pathlib.Path(debian_dir, "dists").glob("*/InRelease")):
        problems.append("no suite found")
    return problems


def main(argv):
    if len(argv) >= 3 and argv[1] == "apply":
        apply(argv[2])
        return 0
    if len(argv) >= 3 and argv[1] == "check":
        problems = check(argv[2], float(argv[3]) if len(argv) > 3 else DEFAULT_MIN_DAYS)
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1 if problems else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
