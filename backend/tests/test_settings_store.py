import os

os.environ["BOBINE_DATABASE_URL"] = "sqlite:///data/test_database.db"

import sqlite3

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.inputs import store as inputs_store
from app.models import Base, Setting


@pytest.fixture()
def database(tmp_path):
    path = tmp_path / "settings.db"
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    yield engine, str(path)
    engine.dispose()


def _insert_first_on_conflict(engine, path: str, key: str, value: str) -> None:
    fired = []

    def competitor(conn, cursor, statement, parameters, context, executemany):
        if fired or not statement.lstrip().upper().startswith("INSERT INTO SETTINGS"):
            return
        fired.append(True)
        other = sqlite3.connect(path)
        try:
            other.execute("INSERT INTO settings (key, value) VALUES (?, ?)", (key, value))
            other.commit()
        finally:
            other.close()

    event.listen(engine, "before_cursor_execute", competitor)


def test_un_ecrivain_concurrent_ne_fait_pas_echouer_l_ecriture(database):
    engine, path = database
    _insert_first_on_conflict(engine, path, inputs_store.KEY, '{"keyboard:x": []}')
    with sessionmaker(bind=engine)() as db:
        inputs_store.save(db, {"keyboard:y": ["play"]})
    with sessionmaker(bind=engine)() as db:
        assert db.get(Setting, inputs_store.KEY).value == '{"keyboard:y": ["play"]}'


def test_l_objet_deja_charge_suit_l_ecriture_et_l_effacement(database):
    from app.database.settings_store import put_setting

    engine, _ = database
    with sessionmaker(bind=engine)() as db:
        db.add(Setting(key="theme", value="ocean"))
        db.commit()
        loaded = db.get(Setting, "theme")
        put_setting(db, "theme", "forest")
        assert loaded.value == "forest"
        put_setting(db, "theme", None)
        db.commit()
        assert db.get(Setting, "theme") is None
        put_setting(db, "absent", None)
        db.commit()


def _settings_reads(engine) -> list[str]:
    reads = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if "FROM settings" in statement:
            reads.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    return reads


def _write_elsewhere(path: str, key: str, value: str) -> None:
    other = sqlite3.connect(path)
    other.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    other.commit()
    other.close()


def test_un_lot_lit_la_table_une_fois(database):
    from app.database.settings_store import get_setting, settings_batch

    engine, path = database
    reads = _settings_reads(engine)
    with sessionmaker(bind=engine)() as db:
        with settings_batch(db):
            assert (get_setting(db, "theme"), get_setting(db, "language"), get_setting(db, "absent")) == (None, None, None)
            with settings_batch(db):
                get_setting(db, "theme")
        assert len(reads) == 1


def test_hors_lot_une_session_ouverte_voit_l_ecriture_d_une_autre(database):
    from app.database.settings_store import get_setting, settings_batch

    engine, path = database
    with sessionmaker(bind=engine)() as db:
        with settings_batch(db):
            assert get_setting(db, "theme") is None
        _write_elsewhere(path, "theme", "ocean")
        assert get_setting(db, "theme") == "ocean"


def test_une_validation_dans_le_lot_oublie_l_instantane(database):
    from app.database.settings_store import get_setting, put_setting, settings_batch

    engine, path = database
    with sessionmaker(bind=engine)() as db:
        with settings_batch(db):
            put_setting(db, "theme", "forest")
            assert get_setting(db, "theme") == "forest"
            db.commit()
            _write_elsewhere(path, "theme", "ocean")
            assert get_setting(db, "theme") == "ocean"
            put_setting(db, "theme", None)
            assert get_setting(db, "theme") is None
