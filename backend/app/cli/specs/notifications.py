from __future__ import annotations

from typing import Any

from .model import Spec
from .route import route


def _feed(payload: Any, _args: Any) -> str:
    return "\n".join(
        f"{item['id']}  {item['timestamp']}  {item['title']}" + (f" : {item['detail']}" if item["detail"] else "")
        for item in payload["items"]
    )


def _states(payload: Any, _args: Any) -> str:
    return "\n".join(f"{state['id']}  {'activée' if state['enabled'] else 'désactivée'}  {state['title']}" for state in payload)


def _state(payload: Any, args: Any) -> str:
    return _states([payload], args)


SPECS: tuple[Spec, ...] = (
    route("notifications", "list", "GET", "/api/notifications", "évènements à notifier, les plus anciens d'abord",
          query=("after:int", "since:float"), human=_feed,
          helps={"after": "identifiant du dernier évènement déjà vu", "since": "instant de départ, en secondes Unix"}),
    route("notifications", "events", "GET", "/api/notifications/events", "évènements notifiables et leur état", human=_states),
    route("notifications", "set", "PUT", "/api/notifications/events/{event}",
          "activer ou désactiver la notification d'un évènement", body=("enabled:bool",), pos=("enabled",), human=_state,
          helps={"event": "identifiant de l'évènement", "enabled": "on ou off"}),
)
