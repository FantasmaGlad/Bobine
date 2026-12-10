"""Bindings between inputs (keyboard, remote, gamepad) and playback actions."""

from fastapi import Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.responses import RemoteInputs
from app.database import get_db
from app.inputs import store
from app.inputs.bindings import DEFAULT_BINDINGS, REMOTE_ACTIONS
from app.inputs.overrides import Overrides, effective_bindings, with_override
from app.events.ws_manager import manager as ws_manager

from .core import router


class InputPatch(BaseModel):
    input: str
    actions: list[str] | None = None


def _payload(overrides: Overrides) -> dict:
    return {
        "actions": list(REMOTE_ACTIONS),
        "defaults": {source: list(actions) for source, actions in DEFAULT_BINDINGS.items()},
        "overrides": {source: list(actions) for source, actions in overrides.items()},
        "bindings": effective_bindings(overrides),
    }


async def _publish(db: Session, overrides: Overrides) -> dict:
    await run_in_threadpool(store.save, db, overrides)
    await ws_manager.broadcast({"event": "inputs_change", "bindings": effective_bindings(overrides)})
    return _payload(overrides)


@router.get("/inputs", response_model=RemoteInputs)
def get_inputs(db: Session = Depends(get_db)):
    """Actions, default table, chosen bindings and applied table."""
    return _payload(store.load(db))


@router.patch("/inputs", response_model=RemoteInputs)
async def patch_input(payload: InputPatch, db: Session = Depends(get_db)):
    """Bind an input to actions in order of preference; empty list: input disabled; `null`: default value."""
    try:
        overrides = with_override(await run_in_threadpool(store.load, db), payload.input, payload.actions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await _publish(db, overrides)


@router.delete("/inputs", response_model=RemoteInputs)
async def reset_inputs(db: Session = Depends(get_db)):
    """Restore the default table for all inputs."""
    return await _publish(db, {})
