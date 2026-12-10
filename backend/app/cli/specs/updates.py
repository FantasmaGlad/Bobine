from __future__ import annotations

from .model import Call, Spec


SPECS: tuple[Spec, ...] = (
    Spec("update", "acknowledge", "acknowledge the result of the last update", lambda c, a: Call("POST", "/api/updates/acknowledge"),
         ("POST /api/updates/acknowledge",), (), lambda p, a: "Update acknowledged."),
)
