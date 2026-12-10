"""Audio routing per radio output: which physical output of the machine each radio output plays on."""

from __future__ import annotations
from app.api.contract import ROUTING_FALLBACKS

import json
import logging
import re
import unicodedata
from typing import Any

from sqlalchemy.orm import Session

from app.api.contract import RADIO_CHANNELS
from app.database.settings_store import get_setting, put_setting

logger = logging.getLogger(__name__)

ROUTES_SETTING = "devices_audio_routes"
FALLBACKS = ROUTING_FALLBACKS
DEFAULT_FALLBACK = "default"
AUDIO_KINDS = ("internal", "hdmi", "usb", "jack", "bluetooth", "virtual", "other")

_MAX_ID = 256
_MAX_LABEL = 120
_MAX_LABELS = 4

_BT_SINK_RE = re.compile(r"^bluez_(?:output|sink)\.((?:[0-9A-Fa-f]{2}_){5}[0-9A-Fa-f]{2})(?:\.|$)")


def stable_sink_key(sink_id: str) -> str:
    """Key that survives a reconnection: `bt:AA:BB:…` for Bluetooth (independent of the A2DP or HFP profile), `node:<PipeWire name>` otherwise (ALSA cards keep their name while the hardware is the same)."""
    match = _BT_SINK_RE.match(sink_id or "")
    if match:
        return "bt:" + match.group(1).replace("_", ":").upper()
    return f"node:{sink_id}"


def normalize_label(text: str) -> str:
    """Case, accents and punctuation ignored: "Haut‑parleurs (Realtek)" matches "haut parleurs realtek"."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    base = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", base.lower()).strip()


def describe_sink(sink: dict[str, Any]) -> dict[str, Any]:
    """Persistent descriptor of an `audio_list()` entry (Bobine alias included for display)."""
    sink_id = str(sink.get("id") or "")
    labels: list[str] = []
    for candidate in (sink.get("name"), sink.get("description")):
        text = str(candidate or "").strip()[:_MAX_LABEL]
        if text and normalize_label(text) not in {normalize_label(x) for x in labels}:
            labels.append(text)
    kind = sink.get("kind") if sink.get("kind") in AUDIO_KINDS else "other"
    display = str(sink.get("alias") or sink.get("name") or sink_id).strip()[:_MAX_LABEL]
    return {
        "sink_id": sink_id[:_MAX_ID],
        "key": stable_sink_key(sink_id)[:_MAX_ID],
        "label": display,
        "labels": labels[:_MAX_LABELS],
        "kind": kind,
    }


def _clean_route(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    sink_id = str(raw.get("sink_id") or "").strip()[:_MAX_ID]
    key = str(raw.get("key") or "").strip()[:_MAX_ID]
    if not sink_id or not key:
        return None
    labels_in = raw.get("labels")
    labels = [str(x).strip()[:_MAX_LABEL] for x in labels_in if isinstance(x, str) and x.strip()] if isinstance(labels_in, list) else []
    fallback = raw.get("fallback")
    return {
        "sink_id": sink_id,
        "key": key,
        "label": str(raw.get("label") or sink_id).strip()[:_MAX_LABEL],
        "labels": labels[:_MAX_LABELS],
        "kind": raw.get("kind") if raw.get("kind") in AUDIO_KINDS else "other",
        "fallback": fallback if fallback in FALLBACKS else DEFAULT_FALLBACK,
    }


def sanitize_routes(raw: Any) -> dict[str, dict[str, Any]]:
    """Valid `{radio output: route}`; unknown or unreadable entries dropped."""
    if not isinstance(raw, dict):
        return {}
    routes: dict[str, dict[str, Any]] = {}
    for channel in RADIO_CHANNELS:
        route = _clean_route(raw.get(channel))
        if route is not None:
            routes[channel] = route
    return routes


def resolve_route(route: dict[str, Any] | None, sinks: list[dict[str, Any]] | None) -> dict[str, Any]:
    """State of a route: `default` (no route), `routed` (output present), `missing` (output unplugged, route kept) or `unknown` (output list unavailable on this platform)."""
    if route is None:
        return {"state": "default", "sink": None}
    if sinks is None:
        return {"state": "unknown", "sink": None}
    candidates = [s for s in sinks if s.get("available", True) and stable_sink_key(str(s.get("id"))) == route["key"]]
    if not candidates:
        return {"state": "missing", "sink": None}
    exact = next((s for s in candidates if s.get("id") == route["sink_id"]), candidates[0])
    return {"state": "routed", "sink": exact}


def player_route_state(route: dict[str, Any] | None, resolution: dict[str, Any]) -> dict[str, Any] | None:
    """What the player of the radio output receives."""
    if route is None:
        return None
    labels = list(route["labels"])
    sink = resolution.get("sink")
    if sink is not None:
        current = describe_sink(sink)["labels"]
        labels = current + [x for x in labels if normalize_label(x) not in {normalize_label(y) for y in current}]
    return {
        "key": route["key"],
        "label": route["label"],
        "match": labels[:_MAX_LABELS],
        "kind": route["kind"],
        "fallback": route["fallback"],
        "state": resolution["state"],
    }


def load_routes(db: Session) -> dict[str, dict[str, Any]]:
    value = get_setting(db, ROUTES_SETTING)
    if not value:
        return {}
    try:
        return sanitize_routes(json.loads(value))
    except (TypeError, ValueError):
        logger.warning("Routes audio illisibles : aucune route appliquée")
        return {}


def save_routes(db: Session, routes: dict[str, dict[str, Any]]) -> None:
    clean = sanitize_routes(routes)
    put_setting(db, ROUTES_SETTING, json.dumps(clean, ensure_ascii=False) if clean else None)
    db.commit()


def load_routes_into_managers(db: Session) -> None:
    """At startup: publish the stored routes in the state of both radio outputs."""
    from app.radio.manager import get_all_radio_managers

    routes = load_routes(db)
    for channel, manager in get_all_radio_managers().items():
        route = routes.get(channel)
        manager.state["route"] = player_route_state(route, resolve_route(route, None))
