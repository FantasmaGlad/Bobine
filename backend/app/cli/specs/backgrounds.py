from __future__ import annotations

from .model import Arg, Call, Spec
from .render import lines
from .route import PAGE, route


SPECS: tuple[Spec, ...] = (
    route("backgrounds", "list", "GET", "/api/backgrounds", "list the backgrounds", query=PAGE, human=lines("{id}  {title}")),
    Spec("backgrounds", "get", "detail of a background", lambda c, a: Call("GET", f"/api/backgrounds/{a.background_id}"),
         ("GET /api/backgrounds/{background_id}",), (Arg(("background_id",), "background identifier", int),),
         lambda p, a: f"{p.get('id')}  {p.get('title')}"),
    Spec("backgrounds", "set", "rename a background",
         lambda c, a: Call("PUT", f"/api/backgrounds/{a.background_id}", {"title": a.title}), ("PUT /api/backgrounds/{background_id}",),
         (Arg(("background_id",), "background identifier", int), Arg(("--title",), "new title")),
         lambda p, a: f"Background {a.background_id} renamed: {p.get('title')}", needs_one_of=("title",)),
    Spec("backgrounds", "rm", "delete a background", lambda c, a: Call("DELETE", f"/api/backgrounds/{a.background_id}"),
         ("DELETE /api/backgrounds/{background_id}",), (Arg(("background_id",), "background identifier", int),),
         lambda p, a: f"Background {a.background_id} deleted.", confirm="Delete the background {background_id}?"),
)
