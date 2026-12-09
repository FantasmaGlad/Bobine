"""Valeurs que l'API, l'interface et la commande `bobine` doivent partager : canaux, sorties, périodes, niveaux, actions."""
from __future__ import annotations

import re

from app.outputs import DEFAULT_OUTPUT, OUTPUTS, display_modes

DEFAULT_PORT = 1903
TIME_OF_DAY = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$", re.ASCII)
FINISHED_IMPORT_STAGES = ("done", "error", "cancelled")
SEARCH_MAX_LENGTH = 200
GITHUB_REPO = "FantasmaGlad/Bobine"
MEBIBYTE = 1024 * 1024
IN_MEMORY_BODY_MAX_BYTES = 16 * MEBIBYTE
AUDIO_UPLOAD_MAX_BYTES = 500 * MEBIBYTE
IMAGE_UPLOAD_MAX_BYTES = 20 * MEBIBYTE
BACKUP_UPLOAD_MAX_BYTES = 2048 * MEBIBYTE
CONFIG_FILE_MAX_BYTES = MEBIBYTE
ROW_ID_MIN = -(2**63)
ROW_ID_MAX = 2**63 - 1

CHANNELS = tuple(output.id for output in OUTPUTS)
DEFAULT_CHANNEL = DEFAULT_OUTPUT.id
RADIO_CHANNELS = tuple(output.radio_channel for output in OUTPUTS)
SCHEDULE_CHANNELS = CHANNELS
SCHEDULE_TARGETS = ("video", "playlist", "radio_playlist")
OVERRIDE_ACTIONS = ("cancelled", "replaced")

DISPLAY_OUTPUTS_BY_CHANNEL = {output.id: output.modes for output in OUTPUTS}
DISPLAY_OUTPUTS = display_modes()
LOCKED_OUTPUTS = ("cinema", "radio", "signage")

DASHBOARD_PERIODS = ("7d", "30d", "this_month", "all")
HISTORY_PERIODS = ("1h", "6h", "24h", "7d", "30d", "this_month", "all")
DASHBOARD_CHANNELS = ("all",) + CHANNELS

SETTING_BOUNDS = {
    "wait_time_between_courses": (0, 3600),
    "volume_default": (0, 100),
    "audio_chain_timer_seconds": (0, 86400),
    "radio_announcement_fade_ms": (0, 10000),
}

LOG_LEVELS = ("debug", "info", "warning", "error", "critical")
LOG_SOURCES = ("technical", "activity")

VIDEO_SORT_FIELDS = ("imported_at", "title", "duration")
SORT_ORDERS = ("asc", "desc")

PLAYBACK_ACTIONS = (
    "load", "load_playlist", "load_background", "load_audio_course", "load_audio_playlist", "play", "pause", "stop",
    "seek", "speed", "volume", "set_sound", "set_subtitle", "next_video", "previous_video", "skip_waiting", "audio_set_background",
    "audio_next_track", "audio_previous_track", "audio_restart_track", "audio_jump_to_track", "audio_set_chain_mode",
    "audio_set_chain_timer", "cinema_command",
)
RADIO_ACTIONS = (
    "load_radio_playlist", "radio_shuffle_all", "play", "pause", "stop", "radio_next_track", "radio_previous_track",
    "radio_jump_to_track", "radio_seek", "volume", "radio_set_sound", "radio_meter", "radio_set_shuffle",
    "radio_set_repeat", "radio_add_to_queue", "radio_play_next", "radio_move_in_queue", "radio_remove_from_queue",
    "radio_play_announcement",
)
PLAYBACK_REPORTS = ("report_position", "video_ended", "audio_report_position", "audio_track_ended", "cinema_report")
RADIO_REPORTS = ("report_position", "radio_track_ended", "radio_report_levels", "radio_report_route", "announcement_ended")
ANNOUNCEMENT_RULE_TYPES = ("every_n_tracks", "every_x_minutes", "fixed_times")
ANNOUNCEMENT_TARGETS = RADIO_CHANNELS
STORAGE_IMPORT_KINDS = ("video", "radio", "audio_course")
MOUNT_MODES = ("ro", "rw")
AUDIO_TEST_CHANNELS = ("left", "right", "both")
ROUTING_FALLBACKS = ("default", "mute")
COACH_MEDIA = ("audio", "audio-playlist")
COACH_CHANNELS = tuple(output.id for output in OUTPUTS if output.coach)
MEDIA_KINDS = ("video", "playlist", "audio", "audio-playlist", "background", "radio-track", "radio-playlist")
PLAYABLE_MEDIA = {
    "video": ("playback", "load", "video_id"),
    "playlist": ("playback", "load_playlist", "playlist_id"),
    "audio": ("playback", "load_audio_course", "audio_course_id"),
    "audio-playlist": ("playback", "load_audio_playlist", "audio_playlist_id"),
    "background": ("playback", "load_background", "background_id"),
    "radio-playlist": ("radio", "load_radio_playlist", "playlist_id"),
    "radio-track": ("radio", "radio_play_next", "track_id"),
}


def regex(values: tuple[str, ...]) -> str:
    """Motif de validation d'un paramètre de requête (`Query(pattern=...)`) qui n'accepte que ces valeurs."""
    return "^(" + "|".join(re.escape(value) for value in values) + ")$"
