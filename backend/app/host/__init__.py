"""Host system: OS key, folder opening, frozen resources, reserved file names, capabilities."""
from .registry import (
    bundle_resources,
    display_name,
    frontend_directory,
    media_read_block_size,
    open_folder,
    opens_folders,
    os_key,
    platform_id,
    rejects_windows_names,
    runs_kiosk_process,
)

__all__ = [
    "bundle_resources", "display_name", "frontend_directory", "media_read_block_size", "open_folder", "opens_folders", "os_key",
    "platform_id", "rejects_windows_names", "runs_kiosk_process",
]
