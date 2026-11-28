"""Correspondances choisies, stockées dans le réglage `remote_bindings`."""

from __future__ import annotations

import json
import logging

from sqlalchemy.orm import Session

from app.inputs.overrides import Overrides, parse_overrides
from app.database.settings_store import get_setting, put_setting

KEY = "remote_bindings"
logger = logging.getLogger(__name__)


def load(db: Session) -> Overrides:
    value = get_setting(db, KEY)
    if not value:
        return {}
    try:
        return parse_overrides(json.loads(value))
    except ValueError as exc:
        logger.warning("Correspondances des entrées illisibles, table par défaut appliquée : %s", exc)
        return {}


def save(db: Session, overrides: Overrides) -> None:
    value = json.dumps({source: list(actions) for source, actions in overrides.items()}, ensure_ascii=False)
    put_setting(db, KEY, value)
    db.commit()
