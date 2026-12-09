from app.desktop.chromium import OFFLINE_FLAGS
from app.desktop.monitors import Monitor
from app.desktop.projector import build_projector_command

class FakeBrowser:
    def poll(self):
        return None


def test_projector_kiosk_never_calls_vendor_services():
    command = build_projector_command("chromium", "http://127.0.0.1:1903/kiosk", Monitor("HDMI-1", 0, 0, 1920, 1080), "/tmp/p")
    assert set(OFFLINE_FLAGS) <= set(command)



def test_the_tray_kiosk_uses_the_same_browser_flags_as_the_projector(monkeypatch, tmp_path):
    from app.desktop import system
    from app.desktop.tray import display as tray_display
    from app.desktop.chromium import KIOSK_FLAGS

    launched = []
    monkeypatch.setattr(tray_display.kiosk_windows, "_profile_factory", lambda: str(tmp_path))
    monkeypatch.setattr(system, "current", lambda: type("Impl", (), {"launch_kiosk": staticmethod(lambda url, args, profile: launched.append(args) or FakeBrowser())}))
    tray_display.launch_kiosk_browser("http://127.0.0.1:1903/kiosk")
    projector = build_projector_command("chromium", "http://127.0.0.1:1903/kiosk", Monitor("HDMI-1", 0, 0, 1920, 1080), "/tmp/p")
    assert launched == [[f"--user-data-dir={tmp_path}", *KIOSK_FLAGS, "http://127.0.0.1:1903/kiosk"]]
    assert set(KIOSK_FLAGS) <= set(projector)
    assert {"--no-first-run", "--noerrdialogs", "--disable-infobars"} <= set(launched[0])
