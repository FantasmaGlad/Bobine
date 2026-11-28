from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value
from sqlalchemy.orm.util import identity_key

from app.models import Setting


def get_setting(db: Session, key: str) -> str | None:
    """Valeur enregistrée d'une clé de `settings`, ou `None` si elle est absente."""
    return db.execute(select(Setting.value).where(Setting.key == key)).scalar_one_or_none()


def put_setting(db: Session, key: str, value: str | None) -> None:
    """Écrit, ou efface avec `None`, une clé de `settings` en une seule instruction, sûre face à un écrivain concurrent."""
    cached = db.identity_map.get(identity_key(Setting, key))
    if value is None:
        db.execute(delete(Setting).where(Setting.key == key))
        if cached is not None:
            db.expunge(cached)
        return
    db.execute(insert(Setting).values(key=key, value=value)
               .on_conflict_do_update(index_elements=[Setting.key], set_={"value": value}))
    if cached is not None:
        set_committed_value(cached, "value", value)
