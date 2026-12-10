"""Signal to the screens that the course metrics changed."""
from app.events.ws_manager import manager as ws_manager

METRICS_CHANGE = "metrics_change"


def metrics_changed(reason: str) -> None:
    ws_manager.broadcast_threadsafe({"event": METRICS_CHANGE, "reason": reason})
