"""Bascule de la sortie affichée : arrêt de ce qui jouait, radio reprise ou mise en pause, diffusion aux écrans."""

import logging

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.api.contract import LOCKED_OUTPUTS
from app.outputs import get_output
from app.playback.manager import get_playback_manager
from app.radio.manager import get_radio_manager
from app.scheduling.radio import activate_radio_output
from app.events.activity_log import log_activity
from app.events.ws_manager import manager as ws_manager

from .display_output import persist_display_output

logger = logging.getLogger(__name__)


async def apply_display_output(db: Session, channel: str, output: str, *, activate_radio: bool = True) -> None:
    """Applique une bascule de mode DÉJÀ validée : persistance, arrêt de ce qui jouait sur la sortie, reprise ou pause de sa radio, diffusion aux clients."""
    previous_output = await run_in_threadpool(persist_display_output, db, channel, output)
    from app import config_mirror

    config_mirror.schedule_mirror()

    if output in LOCKED_OUTPUTS:
        manager = get_playback_manager(channel)
        current = manager.snapshot()
        if current["current_video"] or current["current_background"] or current["current_audio_course"]:
            title = (
                (current["current_video"] or {}).get("title")
                or (current["current_background"] or {}).get("title")
                or (current["current_audio_course"] or {}).get("title")
            )
            await run_in_threadpool(log_activity, db, "playback_stopped", title)
        await manager.stop()

    spec = get_output(channel)
    if "radio" in spec.modes:
        if output == "radio":
            if activate_radio:
                await activate_radio_output(db, spec.radio_channel)
        elif previous_output == "radio":
            await get_radio_manager(spec.radio_channel).pause()

    await ws_manager.broadcast({"event": "display_output", "channel": channel, "output": output})
    logger.info(f"Sortie {channel} basculée sur /{output}")
