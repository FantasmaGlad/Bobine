"""Health check and server time: routes read by the watchdog and by the screens."""

import time

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.responses import Health, ServerTime
from app.database import SessionLocal
from app import host
from app.api.static_files import frontend_out
from app.scheduling.jobs import scheduler_running
from app.host.health import kiosk_process_alive
from app.host.version import get_app_version

router = APIRouter()

_RUNS_KIOSK = host.runs_kiosk_process()


@router.get("/api/health", response_model=Health)
async def health():
    """Machine-readable health check, for any external supervision."""
    components: dict[str, str] = {}

    def _check_database() -> str:
        try:
            db = SessionLocal()
            try:
                db.execute(text("SELECT 1"))
            finally:
                db.close()
            return "ok"
        except Exception:
            return "down"

    components["database"] = await run_in_threadpool(_check_database)

    components["kiosk"] = await run_in_threadpool(kiosk_process_alive) if _RUNS_KIOSK else "n/a"

    components["scheduler"] = "ok" if scheduler_running() else "down"
    components["frontend"] = "ok" if frontend_out.is_dir() else "missing"

    healthy = components["database"] == "ok"
    payload = {"status": "ok" if healthy else "degraded", "version": get_app_version(), "components": components}
    if not healthy:
        return JSONResponse(status_code=503, content=payload)
    return payload


@router.get("/api/time", response_model=ServerTime)
def get_server_time():
    """Server time in Unix milliseconds."""
    return {"server_ts": int(time.time() * 1000)}
