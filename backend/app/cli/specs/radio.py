from __future__ import annotations

from .model import Arg, Call, Spec
from .render import lines
from .route import PAGE, route


SPECS: tuple[Spec, ...] = (
    route("radio-library", "list", "GET", "/api/radio/tracks", "list the tracks of the radio library",
          query=("q", "artist", "album", "genre", "tag") + PAGE, human=lines("{id}  {title}  ({artist})")),
    route("radio-library", "set", "PUT", "/api/radio/tracks/{track_id}", "change the information and the tags of a track",
          body=("title", "artist", "album", "album_artist", "genre", "year:int", "track_number:int", "disc_number:int", "tags:strs"),
          require_one=True),
    Spec("radio-library", "rm", "delete a track", lambda c, a: Call("DELETE", f"/api/radio/tracks/{a.track_id}"),
         ("DELETE /api/radio/tracks/{track_id}",), (Arg(("track_id",), "track identifier", int),),
         lambda p, a: f"Track {a.track_id} deleted.", confirm="Delete the track {track_id} and its file?"),
    route("radio-library", "get", "GET", "/api/radio/tracks/{track_id}", "detail of a track"),
    route("radio-library", "cover", "POST", "/api/radio/tracks/{track_id}/cover", "replace the cover", files=("file",),
          helps={"file": "cover image"}),
    route("radio-library", "artists", "GET", "/api/radio/artists", "list the artists"),
    route("radio-library", "albums", "GET", "/api/radio/albums", "list the albums"),
)
