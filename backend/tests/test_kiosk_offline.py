from app.desktop.chromium import OFFLINE_FLAGS
from app.desktop.monitors import Monitor
from app.desktop.projector import build_projector_command

def test_projector_kiosk_never_calls_vendor_services():
    command = build_projector_command("chromium", "http://127.0.0.1:1903/kiosk", Monitor("HDMI-1", 0, 0, 1920, 1080), "/tmp/p")
    assert set(OFFLINE_FLAGS) <= set(command)



def test_the_tray_kiosk_uses_the_same_browser_flags_as_the_projector(monkeypatch):
    from app.desktop import system, tray_display
    from app.desktop.chromium import KIOSK_FLAGS

    launched = []
    monkeypatch.setattr(system, "current", lambda: type("Impl", (), {"launch_kiosk": staticmethod(lambda url, args: launched.append(args) or True)}))
    tray_display.launch_kiosk_browser("http://127.0.0.1:1903/kiosk")
    projector = build_projector_command("chromium", "http://127.0.0.1:1903/kiosk", Monitor("HDMI-1", 0, 0, 1920, 1080), "/tmp/p")
    assert launched == [[*KIOSK_FLAGS, "http://127.0.0.1:1903/kiosk"]]
    assert set(KIOSK_FLAGS) <= set(projector)
    assert {"--no-first-run", "--noerrdialogs", "--disable-infobars"} <= set(launched[0])
