"""Connected displays and their topology: built-in panel (laptop) or external, per system."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Sequence

from app.desktop import system


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Monitor:
    name: str
    x: int
    y: int
    width: int
    height: int
    primary: bool = False
    builtin: bool = False

    @property
    def resolution(self) -> str:
        return f"{self.width}x{self.height}"


BUILTIN_CONNECTORS = ("eDP", "LVDS", "DSI")


def is_builtin_connector(name: str) -> bool:
    """Built-in panel of a laptop or a tablet, from the connector name (DRM, xrandr)."""
    return name.startswith(BUILTIN_CONNECTORS)


_XRANDR_MONITOR_RE = re.compile(
    r"^\s*\d+:\s+(?P<flags>[+*]*)(?P<name>\S+)\s+(?P<w>\d+)/\d+x(?P<h>\d+)/\d+\+(?P<x>-?\d+)\+(?P<y>-?\d+)"
)


def parse_xrandr_listmonitors(output: str) -> list[Monitor]:
    """Parse the output of `xrandr --listmonitors`."""
    monitors: list[Monitor] = []
    for line in output.splitlines():
        match = _XRANDR_MONITOR_RE.match(line)
        if not match:
            continue
        monitors.append(
            Monitor(
                name=match.group("name"),
                x=int(match.group("x")),
                y=int(match.group("y")),
                width=int(match.group("w")),
                height=int(match.group("h")),
                primary="*" in match.group("flags"),
                builtin=is_builtin_connector(match.group("name")),
            )
        )
    return monitors


_RESOLUTION_RE = re.compile(r"(\d+)\s*x\s*(\d+)")


def parse_macos_displays(profiler_json: str) -> list[Monitor]:
    """Parse `system_profiler SPDisplaysDataType -json`."""
    try:
        data = json.loads(profiler_json)
    except (ValueError, TypeError):
        return []
    monitors: list[Monitor] = []
    for gpu in data.get("SPDisplaysDataType", []) or []:
        for index, display in enumerate(gpu.get("spdisplays_ndrvs", []) or []):
            match = _RESOLUTION_RE.search(str(display.get("_spdisplays_resolution", "")))
            width, height = (int(match.group(1)), int(match.group(2))) if match else (0, 0)
            monitors.append(
                Monitor(
                    name=str(display.get("_name", f"display-{len(monitors)}")),
                    x=0,
                    y=0,
                    width=width,
                    height=height,
                    primary=str(display.get("spdisplays_main", "")).endswith("yes"),
                    builtin=str(display.get("spdisplays_connection_type", "")) == "spdisplays_internal",
                )
            )
    return monitors


def _first_answer(implementation) -> list[Monitor]:
    """First source that answers, in the order of the platform: the native probe answers when it has not failed, the system probe when it finds a display."""
    from app.desktop.native_displays import native_monitors

    for source in implementation.MONITOR_ORDER:
        if source == "native":
            found = native_monitors(implementation.SOURCE_LABEL)
            if found is not None:
                return found
        else:
            found = implementation.probe_monitors()
            if found:
                return found
    return []


def list_monitors() -> list[Monitor]:
    """Connected monitors; empty list when enumeration is impossible (never raises)."""
    try:
        return _first_answer(system.current())
    except Exception as exc:  # pragma: no cover - dépend de l'OS
        logger.warning(f"Énumération des moniteurs impossible ({system.system_name()}) : {exc}")
    return []


def external_monitors(monitors: Sequence[Monitor]) -> list[Monitor]:
    """External monitors: next to a built-in panel, all the others; without a built-in panel, all but the primary."""
    if any(m.builtin for m in monitors):
        return [m for m in monitors if not m.builtin]
    if len(monitors) <= 1:
        return []
    primary = next((m for m in monitors if m.primary), monitors[0])
    return [m for m in monitors if m is not primary and m != primary]


def display_topology(monitors: Sequence[Monitor] | None) -> str:
    """`unknown` (probe failed), `headless`, `builtin_only`, `external_only` or `dual`."""
    if monitors is None:
        return "unknown"
    builtin = any(m.builtin for m in monitors)
    others = sum(1 for m in monitors if not m.builtin)
    if not monitors:
        return "headless"
    if builtin:
        return "dual" if others else "builtin_only"
    return "dual" if others > 1 else "external_only"


MAX_NATIVE_REPORT_BYTES = 64 * 1024


def parse_native_displays(report: str) -> list[Monitor] | None:
    """JSON report of `bobine-devices displays`; None when the probe failed."""
    if len(report) > MAX_NATIVE_REPORT_BYTES:
        return None
    try:
        displays = json.loads(report)["displays"]
        return [
            Monitor(name=str(d["name"]), x=int(d["x"]), y=int(d["y"]), width=int(d["width"]), height=int(d["height"]),
                    primary=bool(d["primary"]), builtin=bool(d["builtin"]))
            for d in displays
        ]
    except (ValueError, TypeError, KeyError):
        return None
