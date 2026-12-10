"""Bounded radio windows: on one output, two active radio schedules never overlap."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from dataclasses import dataclass

from app.models import Schedule, ScheduleTargetType, ScheduleType

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RadioWindow:
    days: frozenset[int]
    start: str
    end: str

    def overlaps(self, other: RadioWindow) -> bool:
        return bool(self.days & other.days) and self.start < other.end and other.start < self.end


def radio_window(target_type: ScheduleTargetType, schedule_type: ScheduleType, active: bool,
                 recurrence_rule: str | None) -> RadioWindow | None:
    """Window of an active recurring radio schedule with an end time; None otherwise (24/7 and endless ambiance take none)."""
    if not active or target_type != ScheduleTargetType.radio_playlist or schedule_type != ScheduleType.recurring:
        return None
    try:
        rule = json.loads(recurrence_rule or "")
        days, start, end = frozenset(rule["days_of_week"]), rule["time"], rule.get("end_time")
    except (TypeError, ValueError, KeyError):
        logger.warning("Règle de récurrence illisible, fenêtre radio ignorée : %r", recurrence_rule)
        return None
    if rule.get("mode") == "24_7" or not end:
        return None
    return RadioWindow(days, start, end)


def window_of(schedule: Schedule) -> RadioWindow | None:
    return radio_window(schedule.target_type, schedule.schedule_type, schedule.active, schedule.recurrence_rule)


def overlapping(window: RadioWindow | None, others: Iterable[Schedule], exclude_id: int | None = None) -> Schedule | None:
    """First schedule of `others` whose radio window overlaps `window`."""
    if window is None:
        return None
    for other in others:
        if exclude_id is not None and other.id == exclude_id:
            continue
        found = window_of(other)
        if found is not None and window.overlaps(found):
            return other
    return None
