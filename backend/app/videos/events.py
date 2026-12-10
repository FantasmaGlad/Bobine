"""Notice of a change of the video library to the connected clients."""

from app.events.ws_manager import manager as ws_manager


def notify_library(reason: str) -> None:
    from app.videos.storyboard import request_storyboards

    ws_manager.broadcast_threadsafe({"event": "library_change", "reason": reason})
    request_storyboards()
