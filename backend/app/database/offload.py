from contextlib import asynccontextmanager
from typing import AsyncIterator, Callable, TypeVar

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.database import SessionLocal, release_session

T = TypeVar("T")


async def run_db(work: Callable[[Session], T]) -> T:
    """Exécute `work` avec une session ouverte et fermée dans un fil du pool, jamais sur la boucle."""
    def run() -> T:
        with SessionLocal() as db:
            return work(db)

    return await run_in_threadpool(run)


@asynccontextmanager
async def session_off_loop() -> AsyncIterator[Session]:
    """Session à passer aux fils du pool ; sa fermeture, qui rend la connexion, se fait hors de la boucle."""
    db = SessionLocal()
    try:
        yield db
    finally:
        await release_session(db)
