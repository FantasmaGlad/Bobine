"""Drive seen as a whole disk (pure data) and identity fingerprints."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PartInfo:
    """One file system of the disk: a partition, or the disk itself when it has no partition table."""

    name: str
    path: str
    fstype: str | None
    label: str | None
    uuid: str | None
    size_bytes: int
    mountpoints: tuple[str, ...] = ()
    partn: str | None = None
    read_only: bool = False
    start_sectors: int | None = None
    whole_disk: bool = False

    @property
    def mounted(self) -> bool:
        return bool(self.mountpoints)


@dataclass(frozen=True)
class DiskInfo:
    diskseq: str | None = field(default=None, kw_only=True)
    name: str
    path: str
    dev_type: str
    size_bytes: int
    vendor: str | None = None
    model: str | None = None
    serial: str | None = None
    transport: str | None = None
    removable: bool = False
    hotplug: bool = False
    read_only: bool = False
    rotational: bool | None = None
    ptable: str | None = None
    sd_card: bool = False
    kind: str = "other"
    partitions: tuple[PartInfo, ...] = field(default_factory=tuple)

    @property
    def mountpoints(self) -> tuple[str, ...]:
        return tuple(m for p in self.partitions for m in p.mountpoints)

    @property
    def display_name(self) -> str:
        for part in self.partitions:
            if part.label:
                return part.label
        parts = [p for p in (self.vendor, self.model) if p]
        return " ".join(parts) if parts else self.name

def identity(disk: DiskInfo) -> dict[str, Any]:
    """What makes this drive itself (and not another one that took the same `/dev/sdX` name): never the mount state, which changes legitimately during the assistant."""
    return {
        "path": disk.path,
        "type": disk.dev_type,
        "diskseq": disk.diskseq,
        "size": disk.size_bytes,
        "vendor": disk.vendor or "",
        "model": disk.model or "",
        "serial": disk.serial or "",
        "transport": disk.transport or "",
        "ptable": disk.ptable or "",
        "parts": [
            [p.partn or "", p.uuid or "", p.fstype or "", p.label or "", p.size_bytes, int(p.whole_disk)]
            for p in sorted(disk.partitions, key=lambda p: (p.partn or "", p.name))
        ],
    }


def _digest(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def hardware_identity(disk: DiskInfo) -> tuple:
    """Physical identity kept across the formatting, including the Linux connection generation."""
    return (disk.path, disk.dev_type, disk.diskseq, disk.serial, disk.size_bytes, disk.vendor, disk.model, disk.transport)


def fingerprint(disk: DiskInfo) -> str:
    return _digest(identity(disk))


def inventory_digest(disks: list[DiskInfo]) -> str:
    """Fingerprint of the whole set of plugged candidate drives."""
    return _digest(sorted([d.path, d.size_bytes, d.serial or "", d.model or "", [p.uuid or "" for p in d.partitions]] for d in disks))


def serial_tail(disk: DiskInfo, n: int = 4) -> str | None:
    cleaned = "".join(c for c in (disk.serial or "") if c.isalnum())
    return cleaned[-n:] if len(cleaned) >= n else (cleaned or None)


@dataclass(frozen=True)
class FormatSpec:
    """What the driver must create: a GPT table, one partition aligned on 1 MiB, a file system (quick format)."""

    fs: str
    label: str
    udisks_type: str
    partition_guid: str
    partition_name: str
    mkfs_args: tuple[str, ...]
    take_ownership: bool
    offset_bytes: int = 1024 * 1024
