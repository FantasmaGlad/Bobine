import logging
import sqlite3
from types import SimpleNamespace

from app.config import _apply_db_overrides


def _settings(tmp_path, rows):
    path = tmp_path / "bobine.db"
    conn = sqlite3.connect(str(path))
    conn.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT)")
    conn.executemany("INSERT INTO settings VALUES (?, ?)", rows)
    conn.commit()
    conn.close()
    return SimpleNamespace(database_url=f"sqlite:///{path}", volume_default=80, radio_volume_default=70)


def test_a_stored_number_overrides_the_file_value(tmp_path):
    settings = _settings(tmp_path, [("volume_default", "35")])
    _apply_db_overrides(settings)
    assert settings.volume_default == 35


def test_an_unreadable_stored_value_is_logged_and_the_file_value_kept(tmp_path, caplog):
    settings = _settings(tmp_path, [("volume_default", "loud"), ("radio_volume_default", "40")])
    with caplog.at_level(logging.WARNING, logger="app.config"):
        _apply_db_overrides(settings)
    assert settings.volume_default == 80
    assert settings.radio_volume_default == 40
    assert [record.args[0] for record in caplog.records] == ["volume_default"]
