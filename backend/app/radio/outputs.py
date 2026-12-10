"""Output of the radio engine: announcements, volume, sound, mix, routing and meter."""

from __future__ import annotations

import time

from .constants import METER_LEASE_SECONDS


class OutputMixin:
    async def play_announcement(
        self, announcement: dict, mode: str, client_ts: float | None = None, deferred_advance: bool = False,
    ):
        self.state["current_announcement"] = {
            "id": announcement["id"], "description": announcement["description"], "mode": mode,
        }
        self.state["tracks_since_announcement"] = 0
        self._deferred_advance_pending = deferred_advance
        self.state["state"] = "announcing"
        await self._emit("radio_play_announcement", client_ts)

    async def announcement_ended(self, client_ts: float | None = None):
        """End of an announcement reported by the /radio player."""
        self.state["current_announcement"] = None
        if self._deferred_advance_pending:
            self._deferred_advance_pending = False
            await self._advance_or_stop(client_ts)
        else:
            self.state["state"] = "playing" if self.state["playing"] else "paused"
            await self._emit("radio_announcement_ended", client_ts)

    async def set_volume(self, volume: float, client_ts: float | None = None):
        self.state["volume"] = max(0, min(100, int(volume)))
        await self._emit("radio_volume", client_ts)

    async def set_sound(self, sound: dict, client_ts: float | None = None):
        """Apply sound settings already validated."""
        self.state["sound"] = sound
        await self._emit("radio_sound_change", client_ts)

    async def set_mix(self, mix: dict, client_ts: float | None = None):
        """Apply a mixing desk already validated."""
        self.state["mix"] = mix
        await self._emit("radio_mix_change", client_ts)

    async def set_route(self, route: dict | None) -> None:
        """Publish the audio route of the output (devices/routing.py); no effect, and no broadcast, when it did not change."""
        if self.state.get("route") == route:
            return
        self.state["route"] = route
        await self._emit("radio_route_change")

    async def request_meter(self) -> None:
        """A mixing interface is open: the player must measure its levels for `METER_LEASE_SECONDS`."""
        self._meter_until = time.monotonic() + METER_LEASE_SECONDS
        if not self.state.get("meter"):
            self.state["meter"] = True
            await self._emit("radio_meter")

    async def _expire_meter(self) -> None:
        if self.state.get("meter") and time.monotonic() >= self._meter_until:
            self.state["meter"] = False
            await self._emit("radio_meter")

    async def relay_levels(self, levels: dict[str, int]) -> None:
        """Relay the levels measured by the player to the interfaces subscribed to this output (light event, stateless)."""
        if levels and self.state.get("meter"):
            await self._broadcast({"event": "radio_levels", "channel": self.channel, "levels": levels})

