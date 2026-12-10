"""Activation of the native media component (`bobine-media`)."""
from __future__ import annotations

import logging
import os
import threading
from typing import Any

logger = logging.getLogger(__name__)

ENV_VARIABLE = "BOBINE_MEDIA_NATIVE"
SETTING_KEY = "media_native"
DEFAULT_VALUE = "true"

_lock = threading.Lock()
_setting_enabled = True
_explicit = False


def parse_setting(value: Any) -> bool:
    """`"true"` only: any other stored value means disabled."""
    return isinstance(value, str) and value.strip().lower() == "true"


def stored_enabled(value: Any) -> bool:
    """Stored value, or the default value when the key was never written."""
    return parse_setting(DEFAULT_VALUE if value is None else value)


def configure(value: Any, explicit: bool = True) -> None:
    """Mirror the persisted setting (called at startup and at every write)."""
    global _setting_enabled, _explicit
    enabled = value if isinstance(value, bool) else parse_setting(value)
    with _lock:
        previous, _setting_enabled, _explicit = _setting_enabled, enabled, explicit
    if previous and not enabled:
        from app.media.sidecar.media_sidecar import close_current_media_client

        close_current_media_client()


def load_from_database(db) -> None:
    """Read the setting in the `settings` table (SQLAlchemy session opened by the caller)."""
    from app.database.settings_store import get_setting

    value = get_setting(db, SETTING_KEY)
    configure(stored_enabled(value), explicit=value is not None)


def reset() -> None:
    """Back to the default value, like a database where the key was never written."""
    configure(DEFAULT_VALUE, explicit=False)


def env_override() -> bool | None:
    """`True` or `False` when the environment forces a choice, `None` when it lets the setting decide."""
    value = os.environ.get(ENV_VARIABLE)
    if value == "1":
        return True
    if value == "0":
        return False
    return None


def setting_enabled() -> bool:
    with _lock:
        return _setting_enabled


def is_enabled() -> bool:
    override = env_override()
    return override if override is not None else setting_enabled()


def source() -> str:
    """`env` (forced), `setting` (stored setting) or `default` (key never written)."""
    if env_override() is not None:
        return "env"
    with _lock:
        return "setting" if _explicit else "default"


def status() -> dict[str, Any]:
    """Real state of the component, for the settings page."""
    from app.media.sidecar.media_sidecar import find_binary, get_media_client

    enabled = is_enabled()
    binary = find_binary()
    result: dict[str, Any] = {
        "enabled": enabled,
        "setting": setting_enabled(),
        "source": source(),
        "forced_by_env": env_override(),
        "available": binary is not None,
        "state": "disabled",
        "binary_version": None,
        "formats": [],
        "reason": None,
    }
    if not enabled:
        return result
    if binary is None:
        result.update(state="absent", reason="missing")
        return result
    client = get_media_client()
    hello = client.check()
    if hello is None:
        result.update(state="fallback", reason=client.last_failure or "unavailable")
        return result
    result.update(state="active", binary_version=hello["binary_version"], formats=hello["formats"])
    return result
