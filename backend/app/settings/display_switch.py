"""Switch of the output shown: stop of what was playing, radio resumed or paused, broadcast to the screens."""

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
    """Apply a mode switch already validated: persistence, stop of what was playing on the output, resume or pause of its radio, broadcast to the clients."""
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
