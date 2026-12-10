from __future__ import annotations

from .model import Arg, Call, Spec
from .route import PAGE, _ints, route


def _set(client, args) -> Call:
    current = client.request("GET", f"/api/radio/playlists/{args.playlist_id}")
    track_ids = _ints(args.track_ids) if args.track_ids is not None else [i["track"]["id"] for i in current.get("items") or []]
    return Call("PUT", f"/api/radio/playlists/{args.playlist_id}", {"name": args.name or current.get("name"), "track_ids": track_ids})

SPECS: tuple[Spec, ...] = (
    route("radio-playlists", "list", "GET", "/api/radio/playlists", "list the radio playlists", query=PAGE),
    route("radio-playlists", "get", "GET", "/api/radio/playlists/{playlist_id}", "detail of a radio playlist"),
    route("radio-playlists", "add", "POST", "/api/radio/playlists", "create a radio playlist",
          body=("name", "track_ids:ints"), pos=("name",), helps={"name": "playlist name"}),
    Spec("radio-playlists", "set", "rename or recompose a radio playlist (the rest is kept)", _set,
         ("PUT /api/radio/playlists/{playlist_id}",),
         (Arg(("playlist_id",), "radio playlist identifier", int), Arg(("--name",), "new name"),
          Arg(("--track-ids",), "tracks, in order (1,2,3)", dest="track_ids")),
         lambda p, a: f"Radio playlist {a.playlist_id} updated.", needs_one_of=("name", "track_ids")),
    route("radio-playlists", "rm", "DELETE", "/api/radio/playlists/{playlist_id}", "delete a radio playlist",
          confirm="Delete the radio playlist {playlist_id}?"),
    route("radio-playlists", "track-add", "POST", "/api/radio/playlists/{playlist_id}/tracks", "add a track at the end",
          body=("track_id:int",), pos=("track_id",)),
    route("radio-playlists", "default", "PUT", "/api/radio/playlists/{playlist_id}/default", "make it the default ambiance"),
    route("radio-playlists", "default-rm", "DELETE", "/api/radio/playlists/{playlist_id}/default", "stop making it the default ambiance"),
)
