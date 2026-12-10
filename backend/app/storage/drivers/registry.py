"""Choice of the storage driver from the deployment profile (same logic as `app/devices/registry.py`)."""

from __future__ import annotations

import logging

from app.host.deployment import get_deployment_profile

from .base import NullStorageDriver, StorageDriver

logger = logging.getLogger(__name__)

_PLANNED = {
    "windows": "Le stockage externe sous Windows (lettres de lecteur, retrait sûr, appareils WPD) est prévu dans une phase ultérieure.",
    "macos": "Le stockage externe sous macOS (diskutil, /Volumes) est prévu dans une phase ultérieure.",
    "android": "Sous Android, le stockage externe (USB OTG, Storage Access Framework, lecture seule) est prévu dans une phase ultérieure.",
}


def build_storage_driver(profile: str | None = None) -> StorageDriver:
    """Linux: lsblk and udisks2; the other profiles get an explicit null driver."""
    profile = profile or get_deployment_profile()
    try:
        if profile == "linux-desktop":
            from .linux.driver import LinuxStorageDriver

            return LinuxStorageDriver()
    except Exception as exc:
        logger.warning("Pilote de stockage indisponible (%s) : %s", profile, exc)
        return NullStorageDriver(f"Le pilote de stockage de ce profil ({profile}) n'a pas pu démarrer.")
    return NullStorageDriver(_PLANNED.get(profile, "Le stockage externe n'est pas disponible sur cette plateforme."))
