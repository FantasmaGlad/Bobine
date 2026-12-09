"""Évènements qui méritent une notification : une seule table, d'où viennent préférences, fil et libellés."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Notice:
    id: str
    title: str
    enabled: bool = True
    recorded_as: tuple[str, ...] = ()
    title_en: str = field(kw_only=True)

    @property
    def setting(self) -> str:
        return f"notify_{self.id}"

    @property
    def events(self) -> tuple[str, ...]:
        """Types du journal d'activité qui valent cet évènement ; le sien par défaut."""
        return self.recorded_as or (self.id,)


IMPORT_EVENTS = (
    "video_imported", "background_imported", "visual_imported", "audio_course_imported",
    "radio_tracks_imported", "radio_announcement_imported", "radio_announcements_imported",
)

CATALOG: tuple[Notice, ...] = (
    Notice("schedule_not_launched", "Cours programmé non lancé", title_en="Scheduled course not launched"),
    Notice("output_lost", "Écran perdu pendant une lecture", title_en="Screen lost during playback"),
    Notice("update_failed", "Échec de la mise à jour", title_en="Update failed"),
    Notice("update_installed", "Mise à jour installée", title_en="Update installed"),
    Notice("port_fallback", "Port de repli", title_en="Fallback port"),
    Notice("import_failed", "Import en échec", title_en="Import failed"),
    Notice("disk_space_low", "Espace disque faible", title_en="Low disk space"),
    Notice("update_available", "Mise à jour disponible", enabled=False, title_en="Update available"),
    Notice("import_finished", "Import terminé", enabled=False, recorded_as=IMPORT_EVENTS, title_en="Import finished"),
    Notice("schedule_launched", "Cours programmé lancé", enabled=False, title_en="Scheduled course launched"),
)

_BY_ID = {notice.id: notice for notice in CATALOG}


def get_notice(notice_id: str) -> Notice | None:
    return _BY_ID.get(notice_id)
