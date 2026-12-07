"""File d'attente des requêtes : jamais plus de requêtes en traitement que de fils pour les servir."""
from __future__ import annotations

import asyncio

import anyio.to_thread
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class RequestAdmission:
    """Une requête garde sa connexion à la base en attendant un fil : au-delà du nombre de fils, les suivantes attendent leur tour ici."""

    def __init__(self, app: ASGIApp, capacity: int | None = None) -> None:
        self.app = app
        self.capacity = capacity
        self._bound: tuple[asyncio.AbstractEventLoop, asyncio.Semaphore] | None = None

    def _slots(self) -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        if self._bound is None or self._bound[0] is not loop:
            capacity = self.capacity or int(anyio.to_thread.current_default_thread_limiter().total_tokens)
            self._bound = (loop, asyncio.Semaphore(capacity))
        return self._bound[1]

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        slots = self._slots()
        await slots.acquire()
        held = True

        def release() -> None:
            nonlocal held
            if held:
                held = False
                slots.release()

        async def admitted_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                release()
            await send(message)

        try:
            await self.app(scope, receive, admitted_send)
        finally:
            release()
