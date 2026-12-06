from __future__ import annotations

import re

_SEPARATORS = re.compile(r"[\\/]")


def file_name(path: str | None) -> str | None:
    """Last segment of a stored path, whichever system wrote it."""
    return _SEPARATORS.split(path)[-1] if path else None
