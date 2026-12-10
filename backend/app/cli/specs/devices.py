from __future__ import annotations

from app.api.contract import AUDIO_TEST_CHANNELS, RADIO_CHANNELS, ROUTING_FALLBACKS

from .model import Spec
from .route import route

_AUDIO = "/api/devices/audio"
_BT = "/api/devices/bluetooth"
_RADIO = {"channel": "radio output"}

SPECS: tuple[Spec, ...] = (
    route("devices", "audio-details", "GET", f"{_AUDIO}/details", "detail of an audio output", query=("id",), pos=("id",)),
    route("devices", "audio-default", "POST", f"{_AUDIO}/default", "choose the default audio output", body=("id",), pos=("id",)),
    route("devices", "audio-volume", "POST", f"{_AUDIO}/volume", "volume or mute of an output",
          body=("id", "volume:float", "muted:bool"), pos=("id",), require_one=True),
    route("devices", "audio-balance", "POST", f"{_AUDIO}/balance", "left-right balance (-1 to 1)",
          body=("id", "balance:float"), pos=("id", "balance")),
    route("devices", "audio-test", "POST", f"{_AUDIO}/test", "test sound on a channel", body=("id", "channel=" + "|".join(AUDIO_TEST_CHANNELS)), pos=("id", "channel"),
          helps={"channel": "channel of the test sound"}),
    route("devices", "audio-profile", "POST", f"{_AUDIO}/profile", "choose a sound card profile",
          body=("id", "index:int"), pos=("id", "index")),
    route("devices", "audio-meta", "PUT", f"{_AUDIO}/meta", "displayed name or hiding of an output",
          body=("id", "alias", "hidden:bool"), pos=("id",), require_one=True),
    route("devices", "bt-permission", "POST", f"{_BT}/permission", "request the Bluetooth permission"),
    route("devices", "bt-power", "POST", f"{_BT}/power", "turn Bluetooth on or off", body=("on:bool",), pos=("on",)),
    route("devices", "bt-scan", "POST", f"{_BT}/scan", "start or stop the scan", body=("on:bool",), pos=("on",),
          helps={"on": "device scan in progress"}),
    route("devices", "bt-pair", "POST", f"{_BT}/pair", "pair a device", body=("address",), pos=("address",)),
    route("devices", "bt-respond", "POST", f"{_BT}/pairing/respond", "accept or refuse a pairing",
          body=("address", "accept:bool"), pos=("address", "accept")),
    route("devices", "bt-connect", "POST", f"{_BT}/connect", "connect a device", body=("address",), pos=("address",)),
    route("devices", "bt-disconnect", "POST", f"{_BT}/disconnect", "disconnect a device", body=("address",), pos=("address",)),
    route("devices", "bt-forget", "POST", f"{_BT}/forget", "forget a device", body=("address",), pos=("address",),
          confirm="Oublier l'appareil {address} ?"),
    route("devices", "routing", "GET", "/api/devices/routing", "audio output of each channel"),
    route("devices", "routing-set", "PUT", "/api/devices/routing", "route a channel to an audio output",
          body=("channel=" + "|".join(RADIO_CHANNELS), "sink_id", "fallback=" + "|".join(ROUTING_FALLBACKS), "clear:bool"),
          pos=("channel",), helps=_RADIO),
    route("devices", "mixer", "GET", "/api/devices/mixer", "mixer per channel"),
    route("devices", "mixer-set", "PUT", "/api/devices/mixer/{channel}", "set the mix of a channel (JSON)",
          body=("mix:json", "sound:json"), require_one=True, helps=_RADIO),
    route("devices", "system-settings", "POST", "/api/devices/system-settings", "open a system setting on the machine",
          body=("target",), pos=("target",), helps={"target": "settings screen: bluetooth or sound"}),
)
