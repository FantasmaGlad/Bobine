from __future__ import annotations

from . import (
    audio, backgrounds, devices, inputs, library, logs, media, playlists, radio, radio_announcements, radio_playlists,
    radio_settings, radio_tags, schedule, signage, storage, system, updates, visuals,
)
from .model import Arg, Call, Spec, UsageError

MODULES = (
    media, library, playlists, schedule, audio, backgrounds, radio, radio_tags, radio_playlists, radio_announcements,
    radio_settings, devices, inputs, signage, visuals, storage, logs, system, updates,
)
SPECS: tuple[Spec, ...] = tuple(spec for module in MODULES for spec in module.SPECS)
COMMAND_HELP = {
    "media": "catalog of all media and their identifiers",
    "play": "play a media item by its identifier",
    "audio-playlists": "audio playlists of coach mode",
    "audio": "audio courses of coach mode",
    "backgrounds": "coach backgrounds",
    "visuals": "visuals shown in a loop (images, GIF, videos)",
    "radio-library": "radio tracks",
    "radio-tags": "radio tags",
    "radio-playlists": "radio playlists and ambiances",
    "radio-announcements": "radio announcements",
    "radio-rules": "reminder rules of the announcements",
    "radio-settings": "sound and default ambiance of the radio outputs",
    "logs-admin": "activity log and technical log",
    "interrupted": "playback interrupted by a restart",
    "inputs": "keys of the keyboard, the remote and the gamepad",
    "signage": "visual loop shown on a channel",
    "notifications": "notified events and their activation",
}

__all__ = ["Arg", "COMMAND_HELP", "Call", "SPECS", "Spec", "UsageError"]
