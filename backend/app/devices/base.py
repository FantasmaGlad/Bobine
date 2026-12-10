"""Common interface of the device drivers (audio, Bluetooth)."""
from __future__ import annotations

import logging

from abc import ABC, abstractmethod
from typing import Any, Callable

logger = logging.getLogger(__name__)

ChangeCallback = Callable[[str], None]


CAPABILITY_KEYS = (
    "audio_list",
    "audio_set_default",
    "audio_set_volume",
    "audio_details",
    "audio_balance",
    "audio_test_tone",
    "audio_profile",
    "audio_route_stream",
    "bluetooth_status",
    "bluetooth_power",
    "bluetooth_scan",
    "bluetooth_pair",
    "bluetooth_connect",
    "bluetooth_forget",
    "system_settings",
)


class DeviceError(Exception):
    """System error converted into a structured answer (never a 500)."""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def unsupported(reason: str, **extra: Any) -> dict[str, Any]:
    """Standard answer of a function the platform does not allow."""
    return {"supported": False, "reason": reason, **extra}


def no_capabilities(reason: str) -> dict[str, dict[str, Any]]:
    """All capabilities false, with the same reason (null driver)."""
    return {key: {"supported": False, "reason": reason} for key in CAPABILITY_KEYS}


class DeviceDriver(ABC):
    """Contract of a driver."""

    name: str = "none"

    def __init__(self) -> None:
        self._on_change: ChangeCallback | None = None

    def set_change_callback(self, callback: ChangeCallback | None) -> None:
        self._on_change = callback

    def _emit(self, scope: str) -> None:
        if self._on_change is not None:
            try:
                self._on_change(scope)
            except Exception as exc:
                logger.debug("_emit : %s", exc)

    async def start(self) -> None:  # pragma: no cover - crochet optionnel
        """Start the long-lived resources (pairing agent, subprocess)."""

    async def stop(self) -> None:  # pragma: no cover - crochet optionnel
        """Release the long-lived resources."""

    @abstractmethod
    async def capabilities(self) -> dict[str, dict[str, Any]]:
        """`{key: {"supported": bool, "reason"?: str}}` for every key of CAPABILITY_KEYS."""

    @abstractmethod
    async def audio_list(self) -> dict[str, Any]:
        """`{"supported": True, "devices": [...], "default_id": str|None}` or `unsupported()`."""

    async def audio_set_default(self, device_id: str) -> None:
        raise DeviceError("unsupported", "Changer la sortie audio par défaut n'est pas possible sur cette plateforme.", 501)

    async def audio_set_volume(self, device_id: str, volume: float | None, muted: bool | None) -> None:
        raise DeviceError("unsupported", "Régler le volume système n'est pas possible sur cette plateforme.", 501)

    async def audio_details(self, device_id: str) -> dict[str, Any]:
        """Analysis of an output: state, channels, rate, format, latency, card, profile, Bluetooth codec, balance."""
        return unsupported("L'analyse détaillée d'une sortie audio n'est pas disponible sur cette plateforme.")

    async def audio_set_balance(self, device_id: str, balance: float) -> None:
        """Left-right balance, from -1 (all left) to +1 (all right), master level kept."""
        raise DeviceError("unsupported", "La balance gauche/droite n'est pas réglable sur cette plateforme.", 501)

    async def audio_test_tone(self, device_id: str, channel: str) -> None:
        """Play a short test tone (`left`, `right` or `both`) on this output."""
        raise DeviceError("unsupported", "Le son de test n'est pas disponible sur cette plateforme.", 501)

    async def audio_set_profile(self, device_id: str, profile_index: int) -> None:
        raise DeviceError("unsupported", "Le changement de profil audio n'est pas possible sur cette plateforme.", 501)

    async def audio_route_stream(self, sink_id: str | None) -> dict[str, Any]:
        """Routing per radio output: bring to `sink_id` the audio stream of the browser that plays the radio on this machine, or give it back to the default output (`None`)."""
        raise DeviceError("unsupported", "Le déplacement du flux audio d'une application n'est pas possible sur cette plateforme.", 501)

    @abstractmethod
    async def bluetooth_status(self) -> dict[str, Any]:
        """`{"supported": True, "powered": bool, "discovering": bool, "devices": [...], "pending_pairing": {...}|None}` or `unsupported()`."""

    async def bluetooth_request_permission(self) -> None:
        """Request the system permission to use Bluetooth (Android: "Nearby devices")."""

    async def bluetooth_set_power(self, on: bool) -> None:
        raise DeviceError("unsupported", "Le Bluetooth ne peut pas être activé ici.", 501)

    async def bluetooth_scan(self, on: bool) -> None:
        raise DeviceError("unsupported", "La recherche Bluetooth n'est pas possible ici.", 501)

    async def bluetooth_pair(self, address: str) -> None:
        raise DeviceError("unsupported", "L'appairage Bluetooth doit se faire dans les réglages du système.", 501)

    async def bluetooth_respond_pairing(self, address: str, accept: bool) -> None:
        raise DeviceError("unsupported", "Aucun appairage en attente.", 501)

    async def bluetooth_connect(self, address: str) -> None:
        raise DeviceError("unsupported", "La connexion Bluetooth n'est pas possible ici.", 501)

    async def bluetooth_disconnect(self, address: str) -> None:
        raise DeviceError("unsupported", "La déconnexion Bluetooth n'est pas possible ici.", 501)

    async def bluetooth_forget(self, address: str) -> None:
        raise DeviceError("unsupported", "L'oubli d'un appareil Bluetooth n'est pas possible ici.", 501)

    async def open_system_settings(self, target: str) -> None:
        """Open the system settings screen (`bluetooth`, `sound`) on the machine."""
        raise DeviceError("unsupported", "Les réglages du système ne peuvent pas être ouverts depuis Bobine ici.", 501)


class NullDriver(DeviceDriver):
    """Driver of the platforms without an implementation: everything is unsupported, nothing crashes."""

    name = "none"

    def __init__(self, reason: str = "Cette plateforme n'est pas encore prise en charge.") -> None:
        super().__init__()
        self.reason = reason

    async def capabilities(self) -> dict[str, dict[str, Any]]:
        return no_capabilities(self.reason)

    async def audio_list(self) -> dict[str, Any]:
        return unsupported(self.reason)

    async def bluetooth_status(self) -> dict[str, Any]:
        return unsupported(self.reason)


__all__: list[str] = [
    "CAPABILITY_KEYS",
    "ChangeCallback",
    "DeviceDriver",
    "DeviceError",
    "NullDriver",
    "no_capabilities",
    "unsupported",
]
