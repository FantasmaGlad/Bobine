import os

os.environ["BOBINE_DATABASE_URL"] = "sqlite:///data/test_database.db"

import ast
import asyncio
import sqlite3
import subprocess
import threading
from pathlib import Path

import httpx

BACKEND = Path(__file__).resolve().parents[1]
SESSION_METHODS = frozenset({
    "add", "add_all", "close", "commit", "delete", "execute", "flush", "get", "merge", "query", "refresh",
    "rollback", "scalar", "scalars",
})
OFFLOADERS = frozenset({"run_in_threadpool", "asyncio.to_thread", "to_thread"})
ALLOWED = {
    ("app/main.py", "lifespan"): "démarrage, avant la première requête servie",
    ("app/database/offload.py", "session_off_loop"): "seule ouverture d'une session pour le code asynchrone",
    ("app/database/__init__.py", "get_db"): "session créée sans entrée-sortie, fermée dans le pool",
}
LOCK_HOLD_SECONDS = 3.0


def _sources() -> dict[str, ast.Module]:
    listing = subprocess.run(["git", "ls-files", "app"], cwd=BACKEND, capture_output=True, text=True, check=True)
    return {name: ast.parse((BACKEND / name).read_text(encoding="utf-8")) for name in listing.stdout.split()
            if name.endswith(".py")}


def _is_session(node: ast.AST) -> bool:
    return (isinstance(node, ast.Name) and node.id == "db") or (isinstance(node, ast.Attribute) and node.attr == "db")


def _own_nodes(function: ast.AsyncFunctionDef):
    pending = list(ast.iter_child_nodes(function))
    while pending:
        node = pending.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        yield node
        pending.extend(ast.iter_child_nodes(node))


def _callee(call: ast.Call) -> str:
    return ast.unparse(call.func)


def _blocking_calls(function: ast.AsyncFunctionDef, coroutines: set[str]) -> set[str]:
    nodes = list(_own_nodes(function))
    awaited = {id(node.value) for node in nodes if isinstance(node, ast.Await)}
    found = set()
    for node in nodes:
        if not isinstance(node, ast.Call) or id(node) in awaited:
            continue
        name = _callee(node)
        if name in OFFLOADERS or name.rsplit(".", 1)[-1] in coroutines:
            continue
        if name == "SessionLocal":
            found.add(name)
        elif isinstance(node.func, ast.Attribute) and node.func.attr in SESSION_METHODS and _is_session(node.func.value):
            found.add(name)
        elif not name.rsplit(".", 1)[-1][:1].isupper() and any(
                _is_session(arg) for arg in [*node.args, *(keyword.value for keyword in node.keywords)]):
            found.add(f"{name}(db)")
    return found


def _violations() -> dict[str, list[str]]:
    sources = _sources()
    functions = [(path, node) for path, tree in sources.items() for node in ast.walk(tree)
                 if isinstance(node, ast.AsyncFunctionDef)]
    coroutines = {node.name for _, node in functions}
    found = {}
    for path, function in functions:
        if (path, function.name) in ALLOWED:
            continue
        calls = _blocking_calls(function, coroutines)
        if calls:
            found[f"{path}:{function.lineno} {function.name}"] = sorted(calls)
    return found


def test_aucun_acces_base_synchrone_sur_la_boucle():
    assert _violations() == {}, "passer l'accès base par run_in_threadpool, run_db ou une route def"


def test_la_garde_reconnait_un_acces_base_dans_une_coroutine():
    tree = ast.parse("async def route(db):\n    db.commit()\n    helper(db)\n    Context(db)\n    SessionLocal()\n    await other(db)\n")
    function = next(node for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef))
    assert _blocking_calls(function, {"other"}) == {"db.commit", "helper(db)", "SessionLocal"}


def _stored(key: str) -> str | None:
    from app.database import SessionLocal
    from app.models import Setting

    with SessionLocal() as db:
        row = db.query(Setting).filter(Setting.key == key).first()
        return row.value if row else None


def _hold_write_lock(path: str, ready: threading.Event, loop_alive: threading.Event, outcome: dict) -> None:
    connection = sqlite3.connect(path, timeout=30, isolation_level=None)
    try:
        connection.execute("BEGIN IMMEDIATE")
        ready.set()
        outcome["loop_alive_while_locked"] = loop_alive.wait(LOCK_HOLD_SECONDS)
        connection.execute("ROLLBACK")
    finally:
        connection.close()


async def _write_while_locked(app, value: str, ready: threading.Event, loop_alive: threading.Event) -> int:
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 50000))
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
        await asyncio.to_thread(ready.wait)
        request = asyncio.create_task(client.put("/api/settings", json={"simplified_ui": value}))
        await asyncio.sleep(0.2)
        loop_alive.set()
        response = await request
        return response.status_code


def test_une_ecriture_bloquee_par_un_verrou_laisse_la_boucle_libre():
    from app.database import engine, init_db
    from app.main import app

    init_db()
    before = _stored("simplified_ui")
    value = "false" if before == "true" else "true"
    ready, loop_alive, outcome = threading.Event(), threading.Event(), {}
    holder = threading.Thread(target=_hold_write_lock, args=(engine.url.database, ready, loop_alive, outcome))
    holder.start()
    try:
        status = asyncio.run(_write_while_locked(app, value, ready, loop_alive))
    finally:
        loop_alive.set()
        holder.join()
    try:
        assert status == 200
        assert outcome["loop_alive_while_locked"] is True
        assert _stored("simplified_ui") == value
    finally:
        asyncio.run(_restore(app, before))


async def _restore(app, value: str | None) -> None:
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 50000))
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
        await client.put("/api/settings", json={"simplified_ui": value or "false"})
