from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.responses import DefaultPlaylists, RadioSound
from app.database import get_db
from app.models import RadioPlaylist
from app.api.schema import RowId

router = APIRouter()


@router.get("/sound", response_model=RadioSound)
def get_radio_sound(channel: str | None = None):
    """Current sound settings of one radio output (network by default): same value as the `sound` field of the broadcast state, for clients without a WebSocket."""
    from app.radio.manager import get_radio_manager

    return get_radio_manager(channel).state["sound"]


@router.put("/sound", response_model=RadioSound)
async def set_radio_sound(payload: dict = Body(...), channel: str | None = None, db: Session = Depends(get_db)):
    """Change the sound settings of one radio output."""
    from app.radio.manager import get_radio_manager
    from app.radio.commands import apply_sound

    return await apply_sound(db, get_radio_manager(channel), payload)


class DefaultPlaylistInput(BaseModel):
    channel: str
    playlist_id: RowId | None = None


@router.get("/default-playlist", response_model=DefaultPlaylists)
def get_default_playlists(db: Session = Depends(get_db)):
    """Default ambiance of every radio output."""
    from app.api.contract import RADIO_CHANNELS
    from app.scheduling.radio import get_radio_default_playlist_override, resolve_radio_default_playlist

    result = {}
    for radio_channel in RADIO_CHANNELS:
        effective = resolve_radio_default_playlist(db, radio_channel)
        result[radio_channel] = {
            "override_playlist_id": get_radio_default_playlist_override(db, radio_channel),
            "effective_playlist_id": effective.id if effective else None,
        }
    return result


@router.put("/default-playlist", response_model=DefaultPlaylists)
def set_default_playlist(payload: DefaultPlaylistInput, db: Session = Depends(get_db)):
    """Choose the default ambiance of one radio output (automatic start, end of a schedule window, switch of the wired output to Radio)."""
    from app.api.contract import RADIO_CHANNELS
    from app.scheduling.radio import set_radio_default_playlist_override

    if payload.channel not in RADIO_CHANNELS:
        expected = " ou ".join(f"'{channel}'" for channel in RADIO_CHANNELS)
        raise HTTPException(status_code=422, detail=f"Sortie radio invalide (attendu {expected})")
    if payload.playlist_id is not None:
        if not db.query(RadioPlaylist).filter(RadioPlaylist.id == payload.playlist_id).first():
            raise HTTPException(status_code=404, detail="Playlist radio non trouvée")
    set_radio_default_playlist_override(db, payload.channel, payload.playlist_id)
    return get_default_playlists(db)
