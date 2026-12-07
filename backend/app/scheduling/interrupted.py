"""Signal aux tableaux de bord que la lecture interrompue d'une sortie a changé."""
from app.events.ws_manager import manager as ws_manager


def interrupted_changed(channel: str) -> None:
    ws_manager.broadcast_threadsafe({"event": "interrupted_change", "channel": channel})
