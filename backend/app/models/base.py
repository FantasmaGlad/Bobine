"""Declarative base, stable identifier and shared enumerations."""

from __future__ import annotations

import enum
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import String, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.catalog.fold import fold
from app.paths.names import file_name
from app.storage.availability import media_available
from app.media.media_formats import BACKGROUND_IMAGE


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class UidMixin:
    """Stable identifier, unique to the object and never changed."""

    __uid_prefix__ = "x"
    uid: Mapped[str | None] = mapped_column(String(32), unique=True, index=True, nullable=True)



class ExternalMediaMixin:
    """Media that may live on an external drive: available only while that drive is plugged in."""

    @property
    def available(self) -> bool:
        return media_available(self.storage_id)

    @property
    def external(self) -> bool:
        return self.storage_id is not None


class StoredFileMixin:
    @property
    def file_name(self) -> str | None:
        return file_name(self.file_path)


class CatalogKeysMixin:
    """Folded keys (case, accents) of the catalog search and sort, recomputed at every write."""

    __catalog_fields__: tuple[str, ...] = ("title",)
    search_key: Mapped[str | None] = mapped_column(String, nullable=True)
    sort_key: Mapped[str | None] = mapped_column(String, nullable=True)

    @staticmethod
    def catalog_keys(fields) -> tuple[str, str]:
        values = [fold(value) for value in fields]
        return " ".join(values), values[0]

    def refresh_catalog_keys(self) -> None:
        self.search_key, self.sort_key = self.catalog_keys(getattr(self, field) for field in self.__catalog_fields__)


@event.listens_for(Base, "before_insert", propagate=True)
@event.listens_for(Base, "before_update", propagate=True)
def _refresh_catalog_keys(mapper, connection, target) -> None:
    if isinstance(target, CatalogKeysMixin):
        target.refresh_catalog_keys()


@event.listens_for(Base, "before_insert", propagate=True)
def _give_uid(mapper, connection, target) -> None:
    if isinstance(target, UidMixin) and not target.uid:
        from app.utils.uid import new_uid

        target.uid = new_uid(target.__uid_prefix__)


class ImportSource(str, enum.Enum):
    upload = "upload"
    watched_folder = "watched_folder"


class ScheduleType(str, enum.Enum):
    once = "once"
    recurring = "recurring"


class ScheduleTargetType(str, enum.Enum):
    video = "video"
    playlist = "playlist"
    radio_playlist = "radio_playlist"


class OverrideAction(str, enum.Enum):
    cancelled = "cancelled"
    replaced = "replaced"


class RadioCoverSource(str, enum.Enum):
    """Origin of a radio track cover: `id3` extracted from the file at import, `manual` supplied or replaced from the administration, `none` no cover."""
    id3 = "id3"
    manual = "manual"
    none = "none"


class RadioAnnouncementRuleType(str, enum.Enum):
    """Trigger type of a reminder rule: between tracks (`every_n_tracks`), at a regular interval (`every_x_minutes`) or at recurring fixed times (`fixed_times`)."""
    every_n_tracks = "every_n_tracks"
    every_x_minutes = "every_x_minutes"
    fixed_times = "fixed_times"


class VisualAssetMixin(StoredFileMixin):
    """Columns of a visual media file (image, GIF or short video), shared by the animated backgrounds and the broadcast visuals."""

    id: Mapped[int] = mapped_column(primary_key=True)
    file_path: Mapped[str] = mapped_column(unique=True)
    title: Mapped[str]
    duration_seconds: Mapped[float | None]
    thumbnail_path: Mapped[str | None]
    imported_at: Mapped[datetime] = mapped_column(default=utcnow)

    @property
    def is_image(self) -> bool:
        return bool(self.file_path) and Path(self.file_path).suffix.lower() in BACKGROUND_IMAGE
