"""Source of an action: readable root, kind and traceability identifier."""

from __future__ import annotations

from dataclasses import dataclass

from app.storage.types import Volume


@dataclass
class Source:
    """What an action must know about a source: readable root, kind, traceability identifier."""

    key: str
    root: str
    portable: bool
    volume: Volume | None
    source_id: str
