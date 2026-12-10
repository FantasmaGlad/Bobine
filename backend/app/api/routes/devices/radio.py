from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.devices.mixer import apply_mixer, mixer_view
from app.devices.routing_view import apply_route, routing_view
from app.devices.service import service
from app.devices.topology_view import topology_view

from .access import Access, guard, log, require_access, translate

router = APIRouter()


class RoutingRequest(BaseModel):
    channel: str
    sink_id: str | None = None
    fallback: str | None = None
    clear: bool = False


class MixerRequest(BaseModel):
    mix: dict | None = None
    sound: dict | None = None


@router.get("/topology")
async def topology(_: Access = Depends(require_access), db: Session = Depends(get_db)) -> dict[str, Any]:
    """Graph from the machine to its audio outputs, Bluetooth, Ethernet, displays and Bobine remotes."""
    return await topology_view(service, db)


@router.get("/routing")
async def get_routing(_: Access = Depends(require_access), db: Session = Depends(get_db)) -> dict[str, Any]:
    return await routing_view(service, db, await guard(service.driver.capabilities()))


@router.put("/routing")
async def set_routing(payload: RoutingRequest, _: Access = Depends(require_access), db: Session = Depends(get_db)) -> dict[str, Any]:
    """Choose or clear the audio output of a radio output, or change its fallback when the output is missing."""
    detail = await translate(apply_route(service, db, payload.channel, payload.sink_id, payload.fallback, payload.clear))
    await run_in_threadpool(log, db, "devices_audio_route", detail[:120])
    await service.reconcile_routes()
    service.notify("routing")
    return await routing_view(service, db, await guard(service.driver.capabilities()))


@router.get("/mixer")
async def get_mixer(_: Access = Depends(require_access)) -> dict[str, Any]:
    return mixer_view()


@router.put("/mixer/{channel}")
async def set_mixer(channel: str, payload: MixerRequest, _: Access = Depends(require_access), db: Session = Depends(get_db)) -> dict[str, Any]:
    """Change the mix or the equalizer of the music of a radio output."""
    await translate(apply_mixer(db, channel, payload.mix, payload.sound))
    return mixer_view()
