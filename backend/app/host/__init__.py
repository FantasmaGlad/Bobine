"""Système hôte : clé d'OS, ouverture de dossier, console, ressources figées, noms de fichiers réservés, capacités."""
from .registry import (
    bundle_resources,
    display_name,
    frontend_directory,
    media_read_block_size,
    open_folder,
    opens_folders,
    os_key,
    platform_id,
    prepare_console,
    rejects_windows_names,
    runs_kiosk_process,
)

__all__ = [
    "bundle_resources", "display_name", "frontend_directory", "media_read_block_size", "open_folder", "opens_folders", "os_key",
    "platform_id", "prepare_console", "rejects_windows_names", "runs_kiosk_process",
]
