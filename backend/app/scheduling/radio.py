"""Radio ambiance: default playlist of each output, launch, return to the ambiance."""

import logging

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.database.offload import session_off_loop
from app.models import (
    RadioPlaylist,
    RadioTrack,
)
from app.outputs import output_of_radio
from app.radio.channels import DEFAULT_RADIO_CHANNEL, normalize_radio_channel
from app.radio.manager import get_all_radio_managers, get_radio_manager
from app.database.settings_store import get_setting, put_setting
from app.settings.display_output import get_display_output_value

logger = logging.getLogger(__name__)


def radio_track_dict(track) -> dict:
    """Shape of a radio track in the state of the RadioPlaybackManager."""
    return {
        "id": track.id,
        "title": track.title,
        "artist": track.artist,
        "album": track.album,
        "genre": track.genre,
        "duration_seconds": track.duration_seconds,
        "cover_url": f"/radio/tracks/{track.id}/cover" if track.cover_path else None,
        "storage_id": getattr(track, "storage_id", None),
    }


def radio_default_playlist_key(radio_channel: str) -> str:
    """`settings` key of the default ambiance of one radio output (no schema migration: the `settings` table is a plain key and value pair)."""
    return f"radio_default_playlist_id_{normalize_radio_channel(radio_channel)}"


def get_radio_default_playlist_override(db: Session, radio_channel: str) -> int | None:
    """Identifier of the ambiance of the output, or None when none was chosen."""
    value = get_setting(db, radio_default_playlist_key(radio_channel))
    if not value:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def set_radio_default_playlist_override(db: Session, radio_channel: str, playlist_id: int | None) -> None:
    """Store (or clear, with None) the ambiance of an output."""
    put_setting(db, radio_default_playlist_key(radio_channel), None if playlist_id is None else str(playlist_id))
    db.commit()


def resolve_radio_default_playlist(db: Session, radio_channel: str) -> RadioPlaylist | None:
    """Default ambiance of an output: the choice of the output when it still exists, otherwise the playlist marked `is_default`."""
    override_id = get_radio_default_playlist_override(db, radio_channel)
    if override_id is not None:
        playlist = db.query(RadioPlaylist).filter(RadioPlaylist.id == override_id).first()
        if playlist is not None:
            return playlist
    return db.query(RadioPlaylist).filter(RadioPlaylist.is_default == True).first()


def _radio_output_is_audible(db: Session, radio_channel: str) -> bool:
    """True when the radio can be heard: output without a radio mode on screen, or screen switched to the radio."""
    output = output_of_radio(normalize_radio_channel(radio_channel))
    if "radio" not in output.modes:
        return True
    return get_display_output_value(db, output.id) == "radio"


def _playlist_tracks(db: Session, playlist_id: int) -> tuple[int, str, list[dict]] | None:
    playlist = db.query(RadioPlaylist).filter(RadioPlaylist.id == playlist_id).first()
    if not playlist:
        logger.warning(f"Cible programmée introuvable : playlist radio {playlist_id}")
        return None
    sorted_items = sorted(playlist.items, key=lambda item: item.position)
    return playlist.id, playlist.name, [radio_track_dict(item.track) for item in sorted_items if item.track]


async def _launch_radio_target(
    db: Session, playlist_id: int, radio_channel: str = DEFAULT_RADIO_CHANNEL, *, start_paused: bool = False,
) -> None:
    found = await run_in_threadpool(_playlist_tracks, db, playlist_id)
    if found is None:
        return
    ident, name, tracks = found
    if not tracks:
        logger.warning(f"Playlist radio {playlist_id} vide, rien à lancer")
        return
    await get_radio_manager(radio_channel).load_playlist(
        ident, name, tracks, repeat="playlist", start_paused=start_paused,
    )


def _all_tracks(db: Session) -> list[dict]:
    return [radio_track_dict(t) for t in db.query(RadioTrack).all()]


async def _launch_radio_shuffle_all(
    db: Session, radio_channel: str = DEFAULT_RADIO_CHANNEL, *, start_paused: bool = False,
) -> str | None:
    tracks = await run_in_threadpool(_all_tracks, db)
    if not tracks:
        return None
    await get_radio_manager(radio_channel).load_playlist(
        None, "Toute la bibliothèque", tracks, shuffle=True, repeat="playlist", start_paused=start_paused,
    )
    return "Toute la bibliothèque"


async def start_radio_ambiance(
    db: Session, radio_channel: str = DEFAULT_RADIO_CHANNEL, *, start_paused: bool = False,
) -> str | None:
    """Load the default ambiance of an output (choice of the output, otherwise the `is_default` playlist, otherwise the whole library shuffled)."""
    playlist = await run_in_threadpool(resolve_radio_default_playlist, db, radio_channel)
    if playlist is not None:
        await _launch_radio_target(db, playlist.id, radio_channel, start_paused=start_paused)
        return playlist.name
    return await _launch_radio_shuffle_all(db, radio_channel, start_paused=start_paused)


async def activate_radio_output(db: Session, radio_channel: str) -> None:
    """Make a radio output audible: resume a paused playback, or start the ambiance when the engine is stopped."""
    manager = get_radio_manager(radio_channel)
    state = manager.state["state"]
    if state == "idle":
        name = await start_radio_ambiance(db, radio_channel)
        if name is None:
            logger.info(f"Sortie {manager.channel} : bibliothèque radio vide, rien à lancer")
    elif state == "paused":
        await manager.play()


async def autostart_default_radio_playlist() -> None:
    """Autostart at boot: when a radio engine is idle and `radio_autostart_on_boot` is on, load its default ambiance."""
    from app.config import settings as runtime_settings

    if not runtime_settings.radio_autostart_on_boot:
        return
    async with session_off_loop() as db:
        for radio_channel, manager in get_all_radio_managers().items():
            if manager.state["state"] != "idle":
                continue
            if not await run_in_threadpool(_radio_output_is_audible, db, radio_channel):
                continue
            name = await start_radio_ambiance(db, radio_channel)
            if name is not None:
                logger.info(f"Auto-démarrage radio ({radio_channel}) : « {name} »")
            else:
                logger.info(f"Auto-démarrage radio ({radio_channel}) : bibliothèque vide, rien à lancer")


async def _revert_radio_to_default(db: Session, radio_channel: str = DEFAULT_RADIO_CHANNEL) -> None:
    paused = not await run_in_threadpool(_radio_output_is_audible, db, radio_channel)
    if await start_radio_ambiance(db, radio_channel, start_paused=paused) is None:
        await get_radio_manager(radio_channel).stop()
