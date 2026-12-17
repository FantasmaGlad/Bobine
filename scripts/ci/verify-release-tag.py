#!/usr/bin/env python3
"""Refuse a Stable publication unless its tag is annotated, signed by the current key and released from main."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
GIT = "/usr/bin/git"
GPG = "/usr/bin/gpg"
GPGCONF = "/usr/bin/gpgconf"
KEY_FILE = "docs/security/bobine-security-public-key.asc"
MAIN = "refs/remotes/origin/main"
SIGNATURE_MARKER = "-----BEGIN PGP SIGNATURE-----"


def primary_fingerprints(colons: str) -> list[str]:
    fingerprints, expecting = [], False
    for fields in (line.split(":") for line in colons.splitlines()):
        if fields[0] == "pub":
            expecting = True
        elif fields[0] == "fpr" and expecting:
            fingerprints.append(fields[9].upper())
            expecting = False
        elif fields[0] in ("sub", "uid"):
            expecting = False
    return fingerprints


def tag_header(tag_object: str) -> dict[str, str]:
    header = {}
    for line in tag_object.split("\n\n", 1)[0].splitlines():
        field, _, value = line.partition(" ")
        header.setdefault(field, value)
    return header


def signer(status: str) -> str | None:
    lines = [line.split() for line in status.splitlines() if line.startswith("[GNUPG:] ")]
    keywords = {fields[1] for fields in lines if len(fields) > 1}
    if "GOODSIG" not in keywords or keywords & {"BADSIG", "ERRSIG", "EXPSIG", "EXPKEYSIG", "REVKEYSIG", "NO_PUBKEY"}:
        return None
    valid = [fields for fields in lines if fields[1] == "VALIDSIG" and len(fields) >= 12]
    return valid[0][11].upper() if len(valid) == 1 else None


def refusals(tag: str, object_type: str, tag_object: str, signed_by: str | None, trusted: str,
             on_main: bool, version: str) -> list[str]:
    reasons = []
    if not re.fullmatch(r"V\d+\.\d+\.\d+", tag):
        reasons.append(f"{tag!r} is not a Stable tag Vx.y.z")
    if object_type != "tag":
        reasons.append(f"{tag} is a lightweight tag: create it with git tag -s")
    else:
        header = tag_header(tag_object)
        if header.get("tag") != tag or header.get("type") != "commit":
            reasons.append(f"the tag object names {header.get('tag')!r} ({header.get('type')}), not the commit of {tag}")
        if SIGNATURE_MARKER not in tag_object:
            reasons.append(f"{tag} is annotated but not signed")
        elif signed_by is None:
            reasons.append(f"the signature of {tag} does not verify against the key of {KEY_FILE}")
        elif signed_by != trusted:
            reasons.append(f"{tag} is signed by {signed_by}, not by the key of {KEY_FILE} ({trusted})")
    if not on_main:
        reasons.append(f"the commit of {tag} is not on main")
    if tag != f"V{version}":
        reasons.append(f"{tag} differs from VERSION {version!r} of its commit")
    return reasons


def run(*args: str, cwd: Path, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=120, check=check, env=env)


def trusted_fingerprint(repository: Path, environment: dict) -> str:
    armor = run(GIT, "show", f"{MAIN}:{KEY_FILE}", cwd=repository).stdout
    listing = subprocess.run([GPG, "--batch", "--with-colons", "--import-options", "show-only", "--import"],
                             input=armor, capture_output=True, text=True, timeout=120, check=True, env=environment)
    fingerprints = primary_fingerprints(listing.stdout)
    if len(fingerprints) != 1:
        raise ValueError(f"{KEY_FILE} on main must hold exactly one primary key, found {len(fingerprints)}")
    subprocess.run([GPG, "--batch", "--import"], input=armor, capture_output=True, text=True, timeout=120,
                   check=True, env=environment)
    return fingerprints[0]


def verify(tag: str, repository: Path) -> list[str]:
    ref = f"refs/tags/{tag}"
    object_type = run(GIT, "cat-file", "-t", ref, cwd=repository).stdout.strip()
    tag_object = run(GIT, "cat-file", "-p", ref, cwd=repository).stdout if object_type == "tag" else ""
    commit = run(GIT, "rev-parse", "--verify", f"{ref}^{{commit}}", cwd=repository).stdout.strip()
    ancestry = run(GIT, "merge-base", "--is-ancestor", commit, MAIN, cwd=repository, check=False)
    if ancestry.returncode not in (0, 1):
        raise ValueError(f"ancestry of {tag} against main unreadable: {ancestry.stderr.strip()}")
    version = run(GIT, "show", f"{commit}:VERSION", cwd=repository).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="bobine-tag-keyring-") as gnupghome:
        Path(gnupghome).chmod(0o700)
        environment = {**os.environ, "GNUPGHOME": gnupghome}
        trusted = trusted_fingerprint(repository, environment)
        signed_by = None
        if object_type == "tag":
            signed_by = signer(run(GIT, "verify-tag", "--raw", ref, cwd=repository, env=environment, check=False).stderr)
        run(GPGCONF, "--kill", "all", cwd=repository, env=environment)
    return refusals(tag, object_type, tag_object, signed_by, trusted, ancestry.returncode == 0, version)


def main() -> None:
    tag = os.environ["RELEASE_TAG"]
    reasons = verify(tag, ROOT)
    for reason in reasons:
        print(f"::error::{reason}")
    if reasons:
        raise SystemExit(f"Stable publication of {tag} refused.")
    print(f"{tag}: annotated, signed by the key of {KEY_FILE}, on main, equal to VERSION.")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Release tag verification failed: {exc}") from exc
