"""Checksum list written by `sha256sum` (GNU coreutils)."""
import re

LINE = re.compile(r"([0-9a-f]{64}) [ *]([^\s/\\](?:[^/\\]*[^\s/\\])?)")


class ChecksumsError(ValueError):
    """Checksum list with a malformed or repeated line."""


def parse_sha256sums(text: str) -> dict[str, str]:
    """Hexadecimal SHA-256 of each file name of a `sha256sum` list."""
    entries: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        match = LINE.fullmatch(line)
        if match is None:
            raise ChecksumsError(f"malformed line {number}")
        digest, name = match.groups()
        if name in entries:
            raise ChecksumsError(f"file listed twice: {name}")
        entries[name] = digest
    return entries
