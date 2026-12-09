"""Dernier écran d'une sortie parti pendant une lecture : journalisé s'il n'est pas revenu au bout d'un tour de ping."""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from app.api.contract import RADIO_CHANNELS
from app.database.offload import run_db
from app.events.activity_log import log_activity
from app.events.ws_manager import PING_INTERVAL_SECONDS
from app.outputs import get_output, output_of_radio
from app.playback.constants import PlaybackStateEnum
from app.playback.manager import get_playback_manager
from app.radio.manager import get_radio_manager
from app.settings import ui_language

_RADIO_PLAYING = ("playing", "announcing")
_watched: set[str] = set()


def is_playing(channel: str) -> bool:
    if channel in RADIO_CHANNELS:
        return get_radio_manager(channel).snapshot()["state"] in _RADIO_PLAYING
    return get_playback_manager(channel).snapshot()["state"] == PlaybackStateEnum.playing.value


def output_name(channel: str) -> str:
    french = ui_language.served() == ui_language.DEFAULT_LANGUAGE
    if channel in RADIO_CHANNELS:
        output = output_of_radio(channel)
        return output.radio_label if french else output.radio_label_en
    output = get_output(channel)
    return output.label if french else output.label_en


async def last_screen_left(
    channel: str, screens: Callable[[str], int], wait: Callable[[float], Awaitable[object]] = asyncio.sleep,
) -> None:
    """À appeler quand une sortie n'a plus d'écran ; une seule attente par sortie."""
    if channel in _watched or not is_playing(channel):
        return
    _watched.add(channel)
    try:
        await wait(PING_INTERVAL_SECONDS)
    finally:
        _watched.discard(channel)
    if screens(channel) == 0 and is_playing(channel):
        name = output_name(channel)
        await run_db(lambda db: log_activity(db, "output_lost", name))
