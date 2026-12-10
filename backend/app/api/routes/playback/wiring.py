"""Wiring of the playback engines at load: screen count per channel and server-side end of a radio track."""
from app.events.ws_manager import manager as ws_manager

from .core import playback_managers, radio_managers
from .radio_commands import _radio_track_end_fallback


def _make_radio_track_end_fallback(radio_channel: str):
    async def _handler(track_id: int | None) -> None:
        await _radio_track_end_fallback(radio_channel, track_id)
    return _handler


for _manager in playback_managers.values():
    _manager.display_counter = ws_manager.kiosk_count
for _radio_channel, _radio_manager in radio_managers.items():
    _radio_manager.display_counter = ws_manager.kiosk_count
    _radio_manager.track_end_handler = _make_radio_track_end_fallback(_radio_channel)
