"""Layout of the preview sheets of a video: pure computation, shared by the generation and the API."""
from __future__ import annotations

import math
from dataclasses import dataclass

MIN_INTERVAL_SECONDS = 10
MAX_TILES = 240
COLUMNS = 10
ROWS_PER_SHEET = 10
TILE_WIDTH = 320
TILE_HEIGHT = 180


@dataclass(frozen=True)
class StoryboardLayout:
    interval_seconds: int
    count: int
    columns: int
    rows: int
    sheets: int
    tile_width: int
    tile_height: int


def storyboard_layout(duration_seconds: float | None) -> StoryboardLayout | None:
    """One 320x180 thumbnail every 10 s at least, 240 at most, in sheets of 10x10; None without a known duration."""
    if not duration_seconds or duration_seconds <= 0:
        return None
    interval = max(MIN_INTERVAL_SECONDS, math.ceil(duration_seconds / MAX_TILES))
    count = max(1, math.ceil(duration_seconds / interval))
    columns = min(COLUMNS, count)
    rows = min(ROWS_PER_SHEET, math.ceil(count / columns))
    return StoryboardLayout(interval, count, columns, rows, math.ceil(count / (columns * rows)), TILE_WIDTH, TILE_HEIGHT)
