from contextlib import asynccontextmanager
from typing import AsyncIterator, Callable, TypeVar

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.database import SessionLocal, release_session

T = TypeVar("T")


async def run_db(work: Callable[[Session], T]) -> T:
    """Run `work` with a session opened and closed in a pool thread, never on the loop."""
    def run() -> T:
        with SessionLocal() as db:
            return work(db)

    return await run_in_threadpool(run)


@asynccontextmanager
async def session_off_loop() -> AsyncIterator[Session]:
    """Session to hand to pool threads; its close, which returns the connection, happens off the loop."""
    db = SessionLocal()
    try:
        yield db
    finally:
        await release_session(db)
