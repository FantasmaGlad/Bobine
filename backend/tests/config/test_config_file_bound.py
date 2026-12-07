from app import config
from app.api.contract import CONFIG_FILE_MAX_BYTES


def test_a_config_file_within_the_bound_is_read(tmp_path, monkeypatch):
    path = tmp_path / "config.toml"
    path.write_text('[server]\nport = 1904\n', encoding="utf-8")
    monkeypatch.setattr(config, "_global_config_path", lambda: path)
    assert config._read_config_file() == {"server": {"port": 1904}}


def test_an_oversized_config_file_is_ignored_and_reported(tmp_path, monkeypatch, capsys):
    path = tmp_path / "config.toml"
    path.write_text('[server]\nport = 1904\n' + "# " + "x" * CONFIG_FILE_MAX_BYTES + "\n", encoding="utf-8")
    monkeypatch.setattr(config, "_global_config_path", lambda: path)
    assert config._read_config_file() == {}
    assert str(CONFIG_FILE_MAX_BYTES) in capsys.readouterr().err
