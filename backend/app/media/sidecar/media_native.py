"""Activation du composant média natif (`bobine-media`)."""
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
    """`"true"` seulement : toute autre valeur stockée vaut « désactivé »."""
    return isinstance(value, str) and value.strip().lower() == "true"


def stored_enabled(value: Any) -> bool:
    """Valeur stockée, ou valeur par défaut si la clé n'a jamais été écrite."""
    return parse_setting(DEFAULT_VALUE if value is None else value)


def configure(value: Any, explicit: bool = True) -> None:
    """Reflète le réglage persisté (appelé au démarrage et à chaque écriture)."""
    global _setting_enabled, _explicit
    enabled = value if isinstance(value, bool) else parse_setting(value)
    with _lock:
        previous, _setting_enabled, _explicit = _setting_enabled, enabled, explicit
    if previous and not enabled:
        from app.media.sidecar.media_sidecar import close_current_media_client

        close_current_media_client()


def load_from_database(db) -> None:
    """Lit le réglage dans la table `settings` (session SQLAlchemy ouverte par l'appelant)."""
    from app.database.settings_store import get_setting

    value = get_setting(db, SETTING_KEY)
    configure(stored_enabled(value), explicit=value is not None)


def reset() -> None:
    """Retour à la valeur par défaut, comme une base où la clé n'a jamais été écrite."""
    configure(DEFAULT_VALUE, explicit=False)


def env_override() -> bool | None:
    """`True` / `False` si l'environnement impose un choix, `None` s'il laisse le réglage décider."""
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
    """`env` (forçage), `setting` (réglage enregistré) ou `default` (clé jamais écrite)."""
    if env_override() is not None:
        return "env"
    with _lock:
        return "setting" if _explicit else "default"


def status() -> dict[str, Any]:
    """État réel du composant, pour la page Paramètres."""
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
