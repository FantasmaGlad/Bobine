from __future__ import annotations

from .model import Arg, Call, Spec
from .route import PAGE, route


def _video_ids(values: list[int] | None) -> list[dict]:
    return [{"video_id": video_id, "position": index} for index, video_id in enumerate(values or [])]


def _playlist_set(client, args) -> Call:
    current = client.request("GET", f"/api/playlists/{args.playlist_id}")
    name = args.name if args.name is not None else current.get("name")
    if args.clear:
        items: list[dict] = []
    elif args.video is not None:
        items = _video_ids(args.video)
    else:
        items = [{"video_id": item["video"]["id"], "position": i} for i, item in enumerate(current.get("items") or []) if item.get("video")]
    return Call("PUT", f"/api/playlists/{args.playlist_id}", {"name": name, "items": items})




def _audio_items(track_ids: list[int] | None, backgrounds: dict[int, int | None] | None = None) -> list[dict]:
    return [{"audio_track_id": track_id, "position": index, "background_id": (backgrounds or {}).get(track_id)}
            for index, track_id in enumerate(track_ids or [])]


def _audio_playlist_add(client, args) -> Call:
    return Call("POST", "/api/audio-playlists", {"name": args.name, "items": _audio_items(args.track)})


def _audio_playlist_set(client, args) -> Call:
    current = client.request("GET", f"/api/audio-playlists/{args.playlist_id}")
    name = args.name if args.name is not None else current.get("name")
    if args.clear:
        items: list[dict] = []
    else:
        kept = [item for item in current.get("items") or [] if item.get("track")]
        backgrounds = {item["track"]["id"]: (item.get("background") or {}).get("id") for item in kept}
        items = _audio_items(args.track if args.track is not None else [item["track"]["id"] for item in kept], backgrounds)
    return Call("PUT", f"/api/audio-playlists/{args.playlist_id}", {"name": name, "items": items})


_AUDIO_PLAYLIST_ID = Arg(("playlist_id",), "audio playlist identifier", int)
_TRACK = Arg(("--track",), "identifier of an audio track (repeatable, in order)", int, action="append")


SPECS: tuple[Spec, ...] = (
    Spec("playlists", "add", "create a video playlist",
         lambda c, a: Call("POST", "/api/playlists", {"name": a.name, "items": _video_ids(a.video)}), ("POST /api/playlists",),
         (Arg(("name",), "playlist name"), Arg(("--video",), "identifier of a video (repeatable, in order)", int, action="append")),
         lambda p, a: f"Playlist {p.get('id')} created: {p.get('name')}"),
    Spec("playlists", "set", "rename or recompose a playlist", _playlist_set, ("PUT /api/playlists/{playlist_id}",),
         (Arg(("playlist_id",), "playlist identifier", int), Arg(("--name",), "new name"),
          Arg(("--video",), "replaces the content: identifier of a video (repeatable, in order)", int, action="append"),
          Arg(("--clear",), "empties the playlist", action="store_true")),
         lambda p, a: f"Playlist {a.playlist_id} updated: {p.get('name')}", needs_one_of=("name", "video", "clear")),
    Spec("playlists", "rm", "delete a playlist", lambda c, a: Call("DELETE", f"/api/playlists/{a.playlist_id}"),
         ("DELETE /api/playlists/{playlist_id}",), (Arg(("playlist_id",), "playlist identifier", int),),
         lambda p, a: f"Playlist {a.playlist_id} deleted.", confirm="Delete the playlist {playlist_id}?"),
    Spec("playlists", "dup", "duplicate a playlist", lambda c, a: Call("POST", f"/api/playlists/{a.playlist_id}/duplicate"),
         ("POST /api/playlists/{playlist_id}/duplicate",), (Arg(("playlist_id",), "playlist identifier", int),),
         lambda p, a: f"Copy created: {p.get('id')}  {p.get('name')}"),
    route("audio-playlists", "list", "GET", "/api/audio-playlists", "list the audio playlists", query=PAGE),
    route("audio-playlists", "get", "GET", "/api/audio-playlists/{playlist_id}", "detail of an audio playlist"),
    Spec("audio-playlists", "add", "create an audio playlist", _audio_playlist_add, ("POST /api/audio-playlists",),
         (Arg(("name",), "playlist name"), _TRACK), lambda p, a: f"Audio playlist {p.get('id')} created: {p.get('name')}"),
    Spec("audio-playlists", "set", "rename or recompose an audio playlist", _audio_playlist_set,
         ("PUT /api/audio-playlists/{playlist_id}",),
         (_AUDIO_PLAYLIST_ID, Arg(("--name",), "new name"), _TRACK, Arg(("--clear",), "empties the playlist", action="store_true")),
         lambda p, a: f"Audio playlist {a.playlist_id} updated.", needs_one_of=("name", "track", "clear")),
    route("audio-playlists", "rm", "DELETE", "/api/audio-playlists/{playlist_id}", "delete an audio playlist",
          confirm="Delete the audio playlist {playlist_id}?"),
    route("audio-playlists", "dup", "POST", "/api/audio-playlists/{playlist_id}/duplicate", "duplicate an audio playlist"),
)
