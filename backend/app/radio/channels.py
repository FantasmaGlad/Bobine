"""Radio outputs: canonical identifiers and targets of the reminder rules."""

from __future__ import annotations

from typing import Any

from app.api.contract import RADIO_CHANNELS
from app.outputs import DEFAULT_RADIO_CHANNEL


def normalize_radio_channel(value: Any) -> str:
    """Canonical radio output identifier; any missing or unknown value falls back to the default radio."""
    if value in RADIO_CHANNELS:
        return value
    return DEFAULT_RADIO_CHANNEL


def rule_targets_output(target: Any, radio_channel: str) -> bool:
    """True when a reminder rule of target `target` applies to the output `radio_channel`."""
    return normalize_radio_channel(target) == normalize_radio_channel(radio_channel)


def is_radio_channel(value: Any) -> bool:
    return value in RADIO_CHANNELS
