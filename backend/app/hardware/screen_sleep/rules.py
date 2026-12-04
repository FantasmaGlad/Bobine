from typing import Any

MS_PER_MINUTE = 60_000


def turn_off_minutes(timeout_ms: int | None) -> int | None:
    if timeout_ms is None or timeout_ms <= 0:
        return None
    return max(1, round(timeout_ms / MS_PER_MINUTE))


def report(timeout_ms: int | None, can_disable: bool) -> dict[str, Any]:
    minutes = turn_off_minutes(timeout_ms)
    if minutes is None:
        status = "ok"
    else:
        status = "auto" if can_disable else "action"
    return {"supported": True, "turn_off_after_minutes": minutes, "status": status}


def unsupported() -> dict[str, Any]:
    return {"supported": False, "turn_off_after_minutes": None, "status": "ok"}
