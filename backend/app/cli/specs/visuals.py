from __future__ import annotations

from .model import Arg, Call, Spec
from .render import lines
from .route import PAGE, route


SPECS: tuple[Spec, ...] = (
    route("visuals", "list", "GET", "/api/visuals", "list the visuals", query=PAGE, human=lines("{id}  {title}")),
    Spec("visuals", "get", "detail of a visual", lambda c, a: Call("GET", f"/api/visuals/{a.visual_id}"),
         ("GET /api/visuals/{visual_id}",), (Arg(("visual_id",), "visual identifier", int),),
         lambda p, a: f"{p.get('id')}  {p.get('title')}"),
    Spec("visuals", "set", "rename a visual",
         lambda c, a: Call("PUT", f"/api/visuals/{a.visual_id}", {"title": a.title}), ("PUT /api/visuals/{visual_id}",),
         (Arg(("visual_id",), "visual identifier", int), Arg(("--title",), "new title")),
         lambda p, a: f"Visual {a.visual_id} renamed: {p.get('title')}", needs_one_of=("title",)),
    Spec("visuals", "rm", "delete a visual", lambda c, a: Call("DELETE", f"/api/visuals/{a.visual_id}"),
         ("DELETE /api/visuals/{visual_id}",), (Arg(("visual_id",), "visual identifier", int),),
         lambda p, a: f"Visual {a.visual_id} deleted.", confirm="Delete the visual {visual_id}?"),
)
