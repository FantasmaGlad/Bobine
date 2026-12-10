"""Resume position of a schedule interrupted by a server stop."""
from __future__ import annotations

from datetime import datetime

MIN_REMAINING_SECONDS = 20.0


def playback_offset(started_at: datetime, now: datetime, duration_seconds: float | None) -> float | None:
    """Position (in seconds) where to resume a media file started at `started_at`, or `None` when nothing is left to play."""
    if not duration_seconds or duration_seconds <= 0:
        return None
    elapsed = (now - started_at).total_seconds()
    if elapsed < 0 or elapsed > duration_seconds - MIN_REMAINING_SECONDS:
        return None
    return elapsed


def playlist_resume_point(
    durations: list[float | None], gap_seconds: float, elapsed: float
) -> tuple[int, float] | None:
    """Video and position where to resume a playlist started `elapsed` seconds ago, or `None` when it is over."""
    if elapsed < 0:
        return None
    for index, duration in enumerate(durations):
        if not duration or duration <= 0:
            return None
        has_next = index + 1 < len(durations)
        if elapsed <= duration - MIN_REMAINING_SECONDS:
            return index, elapsed
        if elapsed < duration + gap_seconds:
            return (index + 1, 0.0) if has_next else None
        elapsed -= duration + gap_seconds
    return None
