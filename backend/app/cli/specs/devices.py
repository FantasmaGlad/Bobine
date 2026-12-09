from __future__ import annotations

from app.api.contract import AUDIO_TEST_CHANNELS, RADIO_CHANNELS, ROUTING_FALLBACKS

from .model import Spec
from .route import route

_AUDIO = "/api/devices/audio"
_BT = "/api/devices/bluetooth"
_RADIO = {"channel": "sortie radio"}

SPECS: tuple[Spec, ...] = (
    route("devices", "audio-details", "GET", f"{_AUDIO}/details", "détail d'une sortie audio", query=("id",), pos=("id",)),
    route("devices", "audio-default", "POST", f"{_AUDIO}/default", "choisir la sortie audio par défaut", body=("id",), pos=("id",)),
    route("devices", "audio-volume", "POST", f"{_AUDIO}/volume", "volume ou sourdine d'une sortie",
          body=("id", "volume:float", "muted:bool"), pos=("id",), require_one=True),
    route("devices", "audio-balance", "POST", f"{_AUDIO}/balance", "balance gauche-droite (-1 à 1)",
          body=("id", "balance:float"), pos=("id", "balance")),
    route("devices", "audio-test", "POST", f"{_AUDIO}/test", "son de test sur un canal", body=("id", "channel=" + "|".join(AUDIO_TEST_CHANNELS)), pos=("id", "channel"),
          helps={"channel": "canal du son de test"}),
    route("devices", "audio-profile", "POST", f"{_AUDIO}/profile", "choisir un profil de carte son",
          body=("id", "index:int"), pos=("id", "index")),
    route("devices", "audio-meta", "PUT", f"{_AUDIO}/meta", "nom affiché ou masquage d'une sortie",
          body=("id", "alias", "hidden:bool"), pos=("id",), require_one=True),
    route("devices", "bt-permission", "POST", f"{_BT}/permission", "demander l'autorisation Bluetooth"),
    route("devices", "bt-power", "POST", f"{_BT}/power", "allumer ou éteindre le Bluetooth", body=("on:bool",), pos=("on",)),
    route("devices", "bt-scan", "POST", f"{_BT}/scan", "lancer ou arrêter la recherche", body=("on:bool",), pos=("on",),
          helps={"on": "recherche d'appareils en cours"}),
    route("devices", "bt-pair", "POST", f"{_BT}/pair", "appairer un appareil", body=("address",), pos=("address",)),
    route("devices", "bt-respond", "POST", f"{_BT}/pairing/respond", "accepter ou refuser un appairage",
          body=("address", "accept:bool"), pos=("address", "accept")),
    route("devices", "bt-connect", "POST", f"{_BT}/connect", "connecter un appareil", body=("address",), pos=("address",)),
    route("devices", "bt-disconnect", "POST", f"{_BT}/disconnect", "déconnecter un appareil", body=("address",), pos=("address",)),
    route("devices", "bt-forget", "POST", f"{_BT}/forget", "oublier un appareil", body=("address",), pos=("address",),
          confirm="Oublier l'appareil {address} ?"),
    route("devices", "routing", "GET", "/api/devices/routing", "sortie audio de chaque canal"),
    route("devices", "routing-set", "PUT", "/api/devices/routing", "diriger un canal vers une sortie audio",
          body=("channel=" + "|".join(RADIO_CHANNELS), "sink_id", "fallback=" + "|".join(ROUTING_FALLBACKS), "clear:bool"),
          pos=("channel",), helps=_RADIO),
    route("devices", "mixer", "GET", "/api/devices/mixer", "table de mixage par canal"),
    route("devices", "mixer-set", "PUT", "/api/devices/mixer/{channel}", "régler le mixage d'un canal (JSON)",
          body=("mix:json", "sound:json"), require_one=True, helps=_RADIO),
    route("devices", "system-settings", "POST", "/api/devices/system-settings", "ouvrir un réglage du système sur la machine",
          body=("target",), pos=("target",), helps={"target": "écran de réglages : bluetooth ou sound"}),
)
