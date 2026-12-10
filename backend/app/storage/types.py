"""Common types of the external storage (pure data, no I/O)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

KINDS = ("usb", "sd", "hdd", "ssd", "image", "other")

_KEY_SAFE = re.compile(r"[^0-9A-Za-z._-]")


@dataclass(frozen=True)
class Volume:
    """One file system of a removable drive, as the system inventory sees it."""

    key: str
    device: str
    name: str
    fs_uuid: str | None
    label: str | None
    fstype: str | None
    size_bytes: int
    mountpoint: str | None
    mounts: tuple[str, ...] = ()
    mount_options: tuple[str, ...] = ()
    read_only_device: bool = False
    removable: bool = False
    hotplug: bool = False
    transport: str | None = None
    vendor: str | None = None
    model: str | None = None
    serial: str | None = None
    rotational: bool | None = None
    kind: str = "other"
    dev_type: str = "part"
    discard_supported: bool = False
    disk: str | None = None
    sd_card: bool = False

    @property
    def mounted(self) -> bool:
        return bool(self.mountpoint)

    @property
    def mounted_read_only(self) -> bool | None:
        """True when mounted read-only, false when mounted read-write, None when not mounted."""
        if not self.mounted:
            return None
        return self.read_only_device or "ro" in self.mount_options

    @property
    def display_name(self) -> str:
        if self.label:
            return self.label
        parts = [p for p in (self.vendor, self.model) if p]
        return " ".join(parts) if parts else self.name


@dataclass(frozen=True)
class Excluded:
    """A drive Bobine refuses to offer, with the reason (log, tests)."""

    device: str
    reason: str


@dataclass
class Inventory:
    volumes: list[Volume] = field(default_factory=list)
    excluded: list[Excluded] = field(default_factory=list)
    encrypted: list[Volume] = field(default_factory=list)


def uuid_key(fs_uuid: str) -> str:
    return "u-" + _KEY_SAFE.sub("_", fs_uuid.strip().lower())


def make_key(fs_uuid: str | None, serial: str | None, model: str | None, partn: str | None, size: int) -> str:
    """Stable key of a volume: UUID of the file system, otherwise a hardware fingerprint."""
    if fs_uuid:
        return uuid_key(fs_uuid)
    raw = "|".join([serial or "", model or "", partn or "", str(size)])
    return "d-" + hashlib.sha1(raw.encode()).hexdigest()[:12]


def volume_public(volume: Volume) -> dict[str, Any]:
    """Public representation: never a device path (`/dev/...`) nor a serial number."""
    return {
        "key": volume.key,
        "name": volume.display_name,
        "label": volume.label,
        "fstype": volume.fstype,
        "size_bytes": volume.size_bytes,
        "kind": volume.kind,
        "transport": volume.transport,
        "vendor": volume.vendor,
        "model": volume.model,
        "rotational": volume.rotational,
        "mounted": volume.mounted,
        "mounted_read_only": volume.mounted_read_only,
        "uuid_known": bool(volume.fs_uuid),
    }
