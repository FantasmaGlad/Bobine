"""Inputs read by the native component (`bobine-devices inputs --watch`) translated into binding sources."""

from __future__ import annotations

import json

MAX_LINE_CHARS = 1024

REMOTE_KEYS: dict[int, str] = {
    1: "Escape", 28: "Enter", 103: "ArrowUp", 104: "PageUp", 105: "ArrowLeft", 106: "ArrowRight",
    108: "ArrowDown", 109: "PageDown", 113: "AudioVolumeMute", 114: "AudioVolumeDown", 115: "AudioVolumeUp",
    128: "MediaStop", 158: "BrowserBack", 163: "MediaTrackNext", 164: "MediaPlayPause", 165: "MediaTrackPrevious",
    166: "MediaStop", 168: "MediaRewind", 200: "MediaPlay", 201: "MediaPause", 207: "MediaPlay",
    208: "MediaFastForward", 352: "Enter", 353: "Select", 402: "ChannelUp", 403: "ChannelDown",
}

GAMEPAD_BUTTONS: dict[int, int] = {
    0x130: 0, 0x131: 1, 0x134: 2, 0x133: 3, 0x136: 4, 0x137: 5, 0x138: 6, 0x139: 7, 0x13A: 8, 0x13B: 9,
    0x13D: 10, 0x13E: 11, 0x220: 12, 0x221: 13, 0x222: 14, 0x223: 15, 0x13C: 16,
}

STATES = ("press", "repeat", "release")


def source_for(support: str, code: int) -> str | None:
    """Binding source (`key:…` or `pad:…`, the same as the browser) of an evdev code, None when it has no name."""
    if support == "remote" and code in REMOTE_KEYS:
        return f"key:{REMOTE_KEYS[code]}"
    if support == "gamepad" and code in GAMEPAD_BUTTONS:
        return f"pad:{GAMEPAD_BUTTONS[code]}"
    return None


def failure_for(line: str) -> str | None:
    """Failure reported by the component (`{"error": …}`), None for any other line."""
    if len(line) > MAX_LINE_CHARS:
        return None
    try:
        report = json.loads(line)
    except ValueError:
        return None
    error = report.get("error") if isinstance(report, dict) else None
    return error if isinstance(error, str) and error else None


def message_for(line: str) -> dict | None:
    """Message broadcast to the local screens for a line of the component, None for an invalid line or one without a source."""
    if len(line) > MAX_LINE_CHARS:
        return None
    try:
        event = json.loads(line)
    except ValueError:
        return None
    if not isinstance(event, dict):
        return None
    code, state = event.get("code"), event.get("state")
    if not isinstance(code, int) or isinstance(code, bool) or state not in STATES:
        return None
    source = source_for(str(event.get("support")), code)
    if source is None:
        return None
    return {"event": "native_input", "source": source, "state": state}
