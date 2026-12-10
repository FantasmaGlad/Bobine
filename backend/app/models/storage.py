"""Registered external drives and imports from a drive."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow


class ExternalVolume(Base):
    """External drive registered as a "library": identified by the UUID of its file system (never by its mount point, which changes at every plug)."""
    __tablename__ = "external_volumes"

    id: Mapped[int] = mapped_column(primary_key=True)
    fs_uuid: Mapped[str] = mapped_column(unique=True)
    label: Mapped[str | None]
    nickname: Mapped[str | None]
    fstype: Mapped[str | None]
    size_bytes: Mapped[int | None]
    kind: Mapped[str] = mapped_column(default="other")
    enabled: Mapped[bool] = mapped_column(default=True)
    settings: Mapped[str | None] = mapped_column(Text)
    bytes_written: Mapped[int] = mapped_column(default=0)
    last_mount_path: Mapped[str | None]
    last_seen_at: Mapped[datetime | None]
    last_health: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class StorageImport(Base):
    """Record of a media file already imported from a drive (or a portable device) to the local storage."""
    __tablename__ = "storage_imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[str] = mapped_column(index=True)
    rel_path: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int]
    mtime_ns: Mapped[int]
    kind: Mapped[str]
    local_id: Mapped[int | None]
    imported_at: Mapped[datetime] = mapped_column(default=utcnow)
