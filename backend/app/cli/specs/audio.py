from __future__ import annotations

from .model import Arg, Call, Spec
from .render import lines
from .route import PAGE, route


SPECS: tuple[Spec, ...] = (
    route("audio", "list", "GET", "/api/audio", "list the audio courses", query=PAGE, human=lines("{id}  {title}  ({program} {release})")),
    Spec("audio", "get", "detail of an audio course and its tracks", lambda c, a: Call("GET", f"/api/audio/{a.course_id}"),
         ("GET /api/audio/{course_id}",), (Arg(("course_id",), "course identifier", int),),
         lambda p, a: f"{p.get('id')}  {p.get('title')}\n" + "\n".join(f"  {t.get('number')}  {t.get('title')}" for t in p.get("tracks") or [])),
    route("audio", "set", "PUT", "/api/audio/{course_id}", "change the title, program, release or background of an audio course",
          body=("title", "program", "release", "background_id:int", "clear_background:bool"), require_one=True),
    Spec("audio", "rm", "delete an audio course and its files", lambda c, a: Call("DELETE", f"/api/audio/{a.course_id}"),
         ("DELETE /api/audio/{course_id}",), (Arg(("course_id",), "course identifier", int),),
         lambda p, a: f"Course {a.course_id} deleted.", confirm="Delete the audio course {course_id} and its files?"),
    route("audio", "tracks", "GET", "/api/audio/tracks", "list all tracks", query=PAGE),
    route("audio", "programs", "GET", "/api/audio/programs", "known programs"),
    route("audio", "track-set", "PUT", "/api/audio/{course_id}/tracks/{track_id}", "change a track",
          body=("title", "number:int", "background_id:int", "clear_background:bool"), require_one=True,
          helps={"track_id": "track identifier"}),
    route("audio", "reorder", "PUT", "/api/audio/{course_id}/tracks/reorder", "reorder the tracks",
          body=("track_ids:ints",), pos=("track_ids",), helps={"track_ids": "tracks, in the new order"}),
)
