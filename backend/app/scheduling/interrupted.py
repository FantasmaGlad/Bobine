"""Signal to the dashboards that the interrupted playback of an output changed."""
from app.events.ws_manager import manager as ws_manager


def interrupted_changed(channel: str) -> None:
    ws_manager.broadcast_threadsafe({"event": "interrupted_change", "channel": channel})
