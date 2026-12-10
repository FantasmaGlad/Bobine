from __future__ import annotations

from typing import Any

from app.api.contract import CHANNELS, DEFAULT_CHANNEL

from .model import Arg, Call, Spec, UsageError
from .route import route

_CHANNEL = Arg(("--channel",), "playback channel", choices=CHANNELS, default=DEFAULT_CHANNEL)


def _table(payload: Any, _args: Any) -> str:
    rows = [f"{entry['visual_id']}  {entry['play_seconds'] or 'whole video'}{' s' if entry['play_seconds'] else ''}"
        f"  {entry['title']}" for entry in payload.get("items", [])]
    return "\n".join(rows) or "Empty loop."


def _item(raw: str) -> dict:
    visual, _, seconds = raw.partition(":")
    try:
        return {"visual_id": int(visual), "seconds": int(seconds) if seconds else None}
    except ValueError as exc:
        raise UsageError(f"item expected: ID or ID:SECONDS ({raw!r})") from exc


SPECS: tuple[Spec, ...] = (
    route("signage", "list", "GET", "/api/signage", "visual loop shown on a channel",
          query=(f"channel={'|'.join(CHANNELS)}",), human=_table),
    Spec("signage", "set", "replace the visual loop of a channel (visuals, in order)",
         lambda _client, args: Call("PUT", "/api/signage", {"channel": args.channel, "items": [_item(raw) for raw in args.items]}),
         ("PUT /api/signage",),
         (Arg(("items",), "ID or ID:SECONDS (without a duration: 10 s for an image, the whole video)", nargs="+"), _CHANNEL),
         _table),
    Spec("signage", "clear", "empty the visual loop of a channel",
         lambda _client, args: Call("PUT", "/api/signage", {"channel": args.channel, "items": []}),
         ("PUT /api/signage",), (_CHANNEL,), _table, confirm="Empty the visual loop?"),
)
