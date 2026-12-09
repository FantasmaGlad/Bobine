import urllib.request

from app.desktop.tray import display as tray_display, urls as tray_urls
from app.network import port


def _boom(*_args, **_kwargs):
    raise OSError("refused")


def test_unreadable_port_is_logged(monkeypatch, caplog):
    monkeypatch.setattr(port, "current_port", _boom)
    with caplog.at_level("DEBUG", logger=tray_urls.logger.name):
        assert tray_urls._admin_port() == port.DEFAULT_PORT
    assert "refused" in caplog.text


def test_unreadable_display_mode_is_logged(monkeypatch, caplog):
    monkeypatch.setattr(urllib.request, "urlopen", _boom)
    with caplog.at_level("DEBUG", logger=tray_display.logger.name):
        assert tray_display._get_wired_display_mode() == "headless"
    assert "refused" in caplog.text
