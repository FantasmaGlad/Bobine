import os

os.environ["BOBINE_DATABASE_URL"] = "sqlite:///data/test_database.db"

import asyncio

import httpx
from sqlalchemy import event


def _request(app, method: str, path: str, body=None) -> int:
    async def run() -> int:
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 50000))
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            return (await client.request(method, path, json=body)).status_code

    return asyncio.run(run())


def test_les_reglages_sont_lus_en_une_requete_et_la_connexion_est_rendue():
    from app.database import engine, init_db
    from app.main import app

    init_db()
    reads = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if "FROM settings" in statement:
            reads.append(statement)

    from app.database import SessionLocal
    from app.database.settings_store import get_setting

    with SessionLocal() as db:
        before = get_setting(db, "simplified_ui")
    event.listen(engine, "before_cursor_execute", record)
    try:
        assert _request(app, "GET", "/api/settings") == 200
        assert len(reads) == 1
        assert engine.pool.checkedout() == 0
        reads.clear()
        assert _request(app, "PUT", "/api/settings", {"simplified_ui": "false" if before == "true" else "true"}) == 200
        assert len(reads) == 2
        assert engine.pool.checkedout() == 0
    finally:
        event.remove(engine, "before_cursor_execute", record)
        _request(app, "PUT", "/api/settings", {"simplified_ui": before or "false"})
