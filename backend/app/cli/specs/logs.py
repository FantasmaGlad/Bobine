from __future__ import annotations

from typing import Any

from .model import Spec
from .route import route


def _feed(payload: Any, _args: Any) -> str:
    return "\n".join(
        f"{item['id']}  {item['timestamp']}  {item['title']}" + (f": {item['detail']}" if item["detail"] else "")
        for item in payload["items"]
    )


def _states(payload: Any, _args: Any) -> str:
    return "\n".join(f"{state['id']}  {'enabled' if state['enabled'] else 'disabled'}  {state['title']}" for state in payload)


def _state(payload: Any, args: Any) -> str:
    return _states([payload], args)


SPECS: tuple[Spec, ...] = (
    route("logs-admin", "activity", "GET", "/api/logs/activity", "activity log", query=("event_type", "limit:int", "offset:int")),
    route("logs-admin", "types", "GET", "/api/logs/activity/event-types", "event types of the activity log"),
    route("logs-admin", "activity-rm", "DELETE", "/api/logs/activity", "erase the chosen entries of the activity log",
          query=("ids:ints", "limit:int"), confirm="Erase these entries of the activity log?", require_one=True,
          helps={"ids": "identifiers of the entries to erase", "limit": "number of most recent entries to erase"}),
    route("logs-admin", "technical", "GET", "/api/logs/technical", "end of the technical log", query=("lines:int",),
          human=lambda payload, args: payload, text=True),
    route("logs-admin", "technical-clear", "DELETE", "/api/logs/technical", "empty the technical log",
          confirm="Empty the technical log?"),
    route("logs-admin", "purge", "POST", "/api/settings/logs/purge", "purge old logs and metrics",
          query=("retention_days:int",), confirm="Purge the old logs and metrics?"),
    route("notifications", "list", "GET", "/api/notifications", "events to notify, oldest first",
          query=("after:int", "since:float"), human=_feed,
          helps={"after": "identifier of the last event already seen", "since": "starting instant, in Unix seconds"}),
    route("notifications", "events", "GET", "/api/notifications/events", "notifiable events and their state", human=_states),
    route("notifications", "set", "PUT", "/api/notifications/events/{event}",
          "enable or disable the notification of an event", body=("enabled:bool",), pos=("enabled",), human=_state,
          helps={"event": "event identifier", "enabled": "on or off"}),
)
