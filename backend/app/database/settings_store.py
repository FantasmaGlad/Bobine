from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import delete, event, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value
from sqlalchemy.orm.util import identity_key

from app.models import Setting


_SNAPSHOT = "bobine_settings"


@event.listens_for(Session, "after_transaction_end")
def _forget_snapshot(session: Session, transaction) -> None:
    session.info.pop(_SNAPSHOT, None)


@contextmanager
def settings_batch(db: Session) -> Iterator[None]:
    """Lit toute la table `settings` en une requête pour les lectures du bloc ; une validation ou une annulation l'oublie."""
    if _SNAPSHOT in db.info:
        yield
        return
    db.info[_SNAPSHOT] = dict(db.execute(select(Setting.key, Setting.value)).all())
    try:
        yield
    finally:
        db.info.pop(_SNAPSHOT, None)


def get_setting(db: Session, key: str) -> str | None:
    """Valeur enregistrée d'une clé de `settings`, ou `None`."""
    values = db.info.get(_SNAPSHOT)
    if values is not None:
        return values.get(key)
    return db.execute(select(Setting.value).where(Setting.key == key)).scalar_one_or_none()


def put_setting(db: Session, key: str, value: str | None) -> None:
    """Écrit, ou efface avec `None`, une clé de `settings` en une seule instruction, sûre face à un écrivain concurrent."""
    cached = db.identity_map.get(identity_key(Setting, key))
    values = db.info.get(_SNAPSHOT)
    if values is not None:
        if value is None:
            values.pop(key, None)
        else:
            values[key] = value
    if value is None:
        db.execute(delete(Setting).where(Setting.key == key))
        if cached is not None:
            db.expunge(cached)
        return
    db.execute(insert(Setting).values(key=key, value=value)
               .on_conflict_do_update(index_elements=[Setting.key], set_={"value": value}))
    if cached is not None:
        set_committed_value(cached, "value", value)
