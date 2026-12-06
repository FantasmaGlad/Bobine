"""Sorties de diffusion : état, mode affiché et commandes de lecture et de radio de chaque sortie."""

from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.contract import PLAYBACK_ACTIONS, RADIO_ACTIONS
from app.api.encoded import encoded
from app.api.paging import TOTAL_HEADER, Window, window
from app.api.responses import OutputState, RadioQueueTrack
from app.api.routes.playback.commands import execute_command
from app.api.routes.playback.core import CommandRejected
from app.settings.display_output import get_display_output_value
from app.settings.display_switch import apply_display_output
from app.database import get_db
from app.database.settings_store import settings_batch
from app.outputs import OUTPUTS, Output, get_output
from app.playback.manager import get_playback_manager
from app.radio.manager import get_radio_manager
from app.radio.queue import queue_page

router = APIRouter(prefix="/api/outputs", tags=["outputs"])


class ModeUpdate(BaseModel):
    mode: str


def _unknown(kind: str, value: str, allowed) -> HTTPException:
    message = {"output": "Sortie inconnue", "action": "Action inconnue"}[kind]
    return HTTPException(status_code=404, detail={"code": f"unknown_{kind}", "message": f"{message} : {value}.", "allowed": list(allowed)})


def _output(output_id: str) -> Output:
    output = get_output(output_id)
    if output is None:
        raise _unknown("output", output_id, [o.id for o in OUTPUTS])
    return output


def _snapshot(output: Output, mode: str) -> dict[str, Any]:
    return {
        "id": output.id, "label": output.label, "wired": output.wired, "coach": output.coach, "modes": list(output.modes),
        "mode": mode,
        "playback": get_playback_manager(output.id).snapshot(), "radio": get_radio_manager(output.radio_channel).snapshot(),
    }


def _state(db: Session, output: Output) -> dict[str, Any]:
    return _snapshot(output, get_display_output_value(db, output.id))


async def _state_off_loop(db: Session, output: Output) -> dict[str, Any]:
    return _snapshot(output, await run_in_threadpool(get_display_output_value, db, output.id))


@router.get("", response_model=list[OutputState])
def list_outputs(db: Session = Depends(get_db)):
    """Chaque sortie avec son mode affiché, l'état de sa lecture et celui de sa radio."""
    with settings_batch(db):
        return encoded(OutputState, [_state(db, output) for output in OUTPUTS])


@router.get("/{output_id}", response_model=OutputState)
def get_output_state(output_id: str, db: Session = Depends(get_db)):
    return encoded(OutputState, _state(db, _output(output_id)))


@router.get("/{output_id}/radio/queue", response_model=list[RadioQueueTrack])
def radio_queue(output_id: str, page: Window = Depends(window)):
    """File de la radio d'une sortie, par page ; le rang d'une piste est `offset` plus sa place dans la page."""
    order = get_radio_manager(_output(output_id).radio_channel).state["order"]
    page.response.headers[TOTAL_HEADER] = str(len(order))
    return encoded(RadioQueueTrack, queue_page(order, page.offset, page.limit), page.response)


@router.put("/{output_id}/mode", response_model=OutputState)
async def set_output_mode(output_id: str, payload: ModeUpdate, db: Session = Depends(get_db)):
    """Bascule le mode affiché d'une sortie (kiosque, cinéma, radio, visuel), sans toucher aux autres."""
    output = _output(output_id)
    if payload.mode not in output.modes:
        raise HTTPException(status_code=422, detail=f"Mode invalide (attendu {' ou '.join(repr(m) for m in output.modes)})")
    await apply_display_output(db, output.id, payload.mode)
    return await _state_off_loop(db, output)


async def _command(db: Session, output: Output, action: str, params: dict[str, Any] | None, channel: str) -> dict[str, Any]:
    try:
        await execute_command({"command": action, "params": {**(params or {}), "channel": channel}}, db)
    except CommandRejected as rejected:
        headers = {"Retry-After": "30"} if rejected.status == 503 else None
        raise HTTPException(
            status_code=rejected.status, headers=headers,
            detail={"code": rejected.reason, "message": rejected.message, "command": action, "channel": rejected.channel},
        ) from rejected
    return await _state_off_loop(db, output)


@router.post("/{output_id}/playback/{action}", response_model=OutputState)
async def playback_action(output_id: str, action: str, params: dict[str, Any] | None = Body(default=None), db: Session = Depends(get_db)):
    """Commande de lecture d'une sortie ; corps JSON : les paramètres de la commande WebSocket."""
    output = _output(output_id)
    if action not in PLAYBACK_ACTIONS:
        raise _unknown("action", action, PLAYBACK_ACTIONS)
    return await _command(db, output, action, params, output.id)


@router.post("/{output_id}/radio/{action}", response_model=OutputState)
async def radio_action(output_id: str, action: str, params: dict[str, Any] | None = Body(default=None), db: Session = Depends(get_db)):
    """Commande de la radio d'une sortie ; même contrat que la lecture."""
    output = _output(output_id)
    if action not in RADIO_ACTIONS:
        raise _unknown("action", action, RADIO_ACTIONS)
    return await _command(db, output, action, params, output.radio_channel)
