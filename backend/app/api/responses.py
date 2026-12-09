from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, List, Literal, Optional

from fastapi import Response
from pydantic import BaseModel, TypeAdapter

from app.api.schema import OpenModel


class Message(BaseModel):
    message: str


class DeletedEntries(Message):
    deleted: int


class NextSchedule(BaseModel):
    run_at: str
    title: str


class RadioArtist(BaseModel):
    name: str
    track_count: int
    album_count: int


class RadioAlbum(BaseModel):
    album: Optional[str] = None
    album_artist: Optional[str] = None
    track_count: int
    year: Optional[int] = None
    cover_track_id: Optional[int] = None


class RadioTagEntry(BaseModel):
    id: int
    name: str


class RadioTagCount(RadioTagEntry):
    track_count: int


class RadioSound(OpenModel):
    enabled: bool
    bands: List[int]
    bass_boost: int
    loudness: bool
    limiter: bool
    preset: Optional[str] = None


class DefaultPlaylist(BaseModel):
    override_playlist_id: Optional[int] = None
    effective_playlist_id: Optional[int] = None


DefaultPlaylists = Dict[str, DefaultPlaylist]


class AnnouncementPlayed(BaseModel):
    id: int
    description: Optional[str] = None


class LaptopLid(BaseModel):
    has_lid: bool
    prevent_sleep: bool


class ScreenSleep(BaseModel):
    supported: bool
    turn_off_after_minutes: Optional[int] = None
    status: Literal["ok", "auto", "action"]


class RemoteInputs(BaseModel):
    actions: List[str]
    defaults: Dict[str, List[str]]
    overrides: Dict[str, List[str]]
    bindings: Dict[str, List[str]]


class SignageEntry(BaseModel):
    visual_id: int
    seconds: Optional[int]
    title: str
    is_image: bool
    play_seconds: Optional[int]
    duration_seconds: Optional[float]


class SignageLoop(BaseModel):
    channel: str
    items: List[SignageEntry]


class OpenedPath(BaseModel):
    status: str
    message: Optional[str] = None


class CancelledJob(BaseModel):
    status: str
    job_id: str


class CourseRatingEntry(BaseModel):
    id: int
    video_id: int
    rating: int
    channel: Optional[str] = None
    source: Optional[str] = None
    created_at: str


class SessionStarted(BaseModel):
    session_id: int


class Health(BaseModel):
    status: str
    version: Optional[str] = None
    components: Dict[str, str]


class ServerTime(BaseModel):
    server_ts: int


class Reference(BaseModel):
    version: Optional[str] = None
    api: Dict[str, Any]
    cli: Dict[str, Any]


class PlaybackSnapshot(OpenModel):
    state: str
    current_video: Any = None
    position_seconds: Any = None
    volume: Any = None
    speed: Any = None
    playlist_id: Any = None
    playlist_name: Any = None
    playlist_index: Any = None
    current_background: Any = None
    current_audio_course: Any = None
    audio_track_index: Any = None
    audio_playing: Any = None
    audio_position_seconds: Any = None
    scheduled_launch: Any = None
    clock: Any = None
    audio_clock: Any = None


class RadioSnapshot(OpenModel):
    state: str
    channel: str
    playlist_id: Any = None
    playlist_name: Any = None
    index: Any = None
    current_track: Any = None
    next_track: Any = None
    queue_length: int = 0
    queue_revision: int = 0
    upcoming_seconds: float = 0.0
    position_seconds: Any = None
    duration_seconds: Any = None
    volume: Any = None
    shuffle: Any = None
    repeat: Any = None
    playing: Any = None
    current_announcement: Any = None
    sound: Any = None
    clock: Any = None


class RadioQueueTrack(BaseModel):
    id: int
    title: Optional[str] = None
    artist: Optional[str] = None
    album: Optional[str] = None
    genre: Optional[str] = None
    duration_seconds: Optional[float] = None
    cover_url: Optional[str] = None
    storage_id: Optional[int] = None



class OutputState(BaseModel):
    id: str
    label: str
    wired: bool
    coach: bool
    modes: list[str]
    mode: str
    playback: PlaybackSnapshot
    radio: RadioSnapshot

class UploadState(BaseModel):
    upload_id: str
    offset: int
    size: int
    complete: bool
    chunk_size: int


def binary(*media_types: str) -> dict:
    return {"response_class": Response,
            "responses": {200: {"description": "Fichier", "content": {kind: {} for kind in media_types}}}}


@lru_cache(maxsize=None)
def _adapter(shape: Any) -> TypeAdapter:
    return TypeAdapter(shape)


def encoded(model: type[BaseModel], content: Any, sub_response: Response | None = None) -> Response:
    """JSON response of an object or a list of objects shaped by `model`, keeping the headers of `sub_response`."""
    adapter = _adapter(List[model] if isinstance(content, list) else model)
    response = Response(adapter.dump_json(adapter.validate_python(content, from_attributes=True)), media_type="application/json")
    if sub_response is not None:
        response.headers.raw.extend(sub_response.headers.raw)
    return response
