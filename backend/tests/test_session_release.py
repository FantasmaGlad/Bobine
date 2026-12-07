import asyncio
import threading

import anyio
import anyio.to_thread

from app.database import get_db
from app.database.offload import session_off_loop


async def _with_every_request_thread_busy(scenario) -> None:
    limiter = anyio.to_thread.current_default_thread_limiter()
    free = threading.Event()
    try:
        async with anyio.create_task_group() as group:
            for _ in range(int(limiter.total_tokens)):
                group.start_soon(anyio.to_thread.run_sync, free.wait)
            while limiter.borrowed_tokens < limiter.total_tokens:
                await asyncio.sleep(0.01)
            try:
                await asyncio.wait_for(scenario(), timeout=5)
            finally:
                free.set()
    finally:
        free.set()


def test_a_request_session_is_released_while_every_request_thread_is_busy():
    async def scenario() -> None:
        sessions = get_db()
        await sessions.__anext__()
        await sessions.aclose()

    asyncio.run(_with_every_request_thread_busy(scenario))


def test_an_offloaded_session_is_released_while_every_request_thread_is_busy():
    async def scenario() -> None:
        async with session_off_loop():
            pass

    asyncio.run(_with_every_request_thread_busy(scenario))
