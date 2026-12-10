from __future__ import annotations

from app.api.contract import COACH_MEDIA, CHANNELS, COACH_CHANNELS, DEFAULT_CHANNEL, MEDIA_KINDS, PLAYABLE_MEDIA

from .model import Arg, Call, Spec
from .render import minutes
from .route import route


def _catalog_lines(payload, args) -> str:
    rows = [f"{e['kind']:<15} {e['id']:>5}  {e['title']}  ({e.get('subtitle') or '-'}, {minutes(e.get('duration_seconds'))})"
            + ("" if e.get("available") else "  [indisponible]") for e in (payload or {}).get("items", [])]
    return "\n".join(rows) + f"\n{len(rows)} of {(payload or {}).get('total', 0)}"


def _play(kind: str) -> Spec:
    family, action, param = PLAYABLE_MEDIA[kind]

    def request(client, args) -> Call:
        return Call("POST", f"/api/outputs/{args.channel}/{family}/{action}", {param: args.id})

    route_key = f"POST /api/outputs/{{output_id}}/{family}/{{action}}"
    return Spec("play", kind, f"play a media item of type {kind}", request, (route_key,),
                (Arg(("id",), "identifier (bobine media list)", int),
                 Arg(("--channel",), "playback channel", choices=COACH_CHANNELS if kind in COACH_MEDIA else CHANNELS,
                     default=DEFAULT_CHANNEL)),
                lambda p, a: f"{kind} {a.id} started on {a.channel}.")


SPECS: tuple[Spec, ...] = (
    route("media", "list", "GET", "/api/media", "media of all libraries, with their playback identifier",
          query=("kind=" + "|".join(MEDIA_KINDS), "q", "limit:int", "offset:int"), human=_catalog_lines,
          helps={"kind": "media type", "limit": "page size (total in the response)"}),
    *(_play(kind) for kind in PLAYABLE_MEDIA),
)
