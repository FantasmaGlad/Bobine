from __future__ import annotations

from app.api.contract import RADIO_CHANNELS

from .model import Spec
from .route import route

_CHANNEL = "channel=" + "|".join(RADIO_CHANNELS)
_HELPS = {"channel": "radio output"}

SPECS: tuple[Spec, ...] = (
    route("radio-settings", "sound", "GET", "/api/radio/sound", "sound settings of a radio output", query=(_CHANNEL,),
          helps=_HELPS),
    route("radio-settings", "sound-set", "PUT", "/api/radio/sound", "set the sound of a radio output (JSON)",
          query=(_CHANNEL,), body=("sound:json",), pos=("sound",), raw="sound", helps=_HELPS),
    route("radio-settings", "defaults", "GET", "/api/radio/default-playlist", "default ambiances of the outputs"),
    route("radio-settings", "default-set", "PUT", "/api/radio/default-playlist", "choose the default ambiance of an output",
          body=(_CHANNEL, "playlist_id:int"), pos=("channel",),
          helps={**_HELPS, "playlist_id": "ambiance playlist of the output (absent: shared default playlist)"}),
)
