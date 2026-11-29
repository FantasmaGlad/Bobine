from pathlib import Path

from app.desktop.monitors import Monitor, display_topology, external_monitors, parse_drm_connectors, parse_xrandr_listmonitors
from app.desktop.system import linux


def _monitor(name, primary=False, builtin=False):
    return Monitor(name=name, x=0, y=0, width=1920, height=1080, primary=primary, builtin=builtin)


def test_the_four_topologies_and_a_failed_probe():
    laptop = _monitor("eDP-1", primary=True, builtin=True)
    hdmi = _monitor("HDMI-1")
    assert display_topology(None) == "unknown"
    assert display_topology([]) == "headless"
    assert display_topology([laptop]) == "builtin_only"
    assert display_topology([hdmi]) == "external_only"
    assert display_topology([laptop, hdmi]) == "dual"
    assert display_topology([_monitor("DP-1", primary=True), hdmi]) == "dual"


def test_a_laptop_screen_is_never_external_even_when_the_tv_is_primary():
    laptop = _monitor("eDP-1", builtin=True)
    tv = _monitor("HDMI-1", primary=True)
    assert external_monitors([laptop, tv]) == [tv]
    assert external_monitors([laptop]) == []


def test_a_single_desktop_monitor_stays_the_administration_screen():
    assert external_monitors([_monitor("HDMI-1", primary=True)]) == []


def test_xrandr_names_tell_the_builtin_panel():
    output = "Monitors: 2\n 0: +*eDP-1 3072/340x1920/220+0+0  eDP-1\n 1: +HDMI-1 1920/530x1080/300+3072+0  HDMI-1\n"
    assert [(m.name, m.builtin) for m in parse_xrandr_listmonitors(output)] == [("eDP-1", True), ("HDMI-1", False)]


def test_drm_connectors_without_xrandr_and_with_the_lid_closed():
    connectors = [("eDP-1", "connected", "1920x1200"), ("HDMI-A-1", "connected", "3840x2160"), ("DP-1", "disconnected", "")]
    open_lid = parse_drm_connectors(connectors)
    assert [(m.name, m.builtin, m.primary, m.resolution) for m in open_lid] == [("eDP-1", True, True, "1920x1200"), ("HDMI-A-1", False, False, "3840x2160")]
    closed = parse_drm_connectors(connectors, lid_closed=True)
    assert [(m.name, m.primary) for m in closed] == [("HDMI-A-1", True)]
    assert display_topology(closed) == "external_only"


def test_linux_reads_connectors_and_lid_from_sysfs(tmp_path: Path):
    for name, status, modes in (("card0-eDP-1", "connected", "1920x1200\n1280x800\n"), ("card0-HDMI-A-1", "disconnected", "")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "status").write_text(status + "\n")
        (tmp_path / name / "modes").write_text(modes)
    assert linux._drm_connectors(tmp_path) == [("HDMI-A-1", "disconnected", ""), ("eDP-1", "connected", "1920x1200")]
    lid = tmp_path / "lid" / "LID"
    lid.mkdir(parents=True)
    (lid / "state").write_text("state:      closed\n")
    assert linux._lid_closed(tmp_path / "lid") is True
    assert linux._lid_closed(tmp_path / "absent") is False


def test_the_native_report_becomes_monitors():
    from app.desktop.monitors import parse_native_displays

    report = '{"displays":[{"name":"display-1","x":0,"y":0,"width":2560,"height":1600,"primary":true,"builtin":true},' \
             '{"name":"display-2","x":2560,"y":0,"width":1920,"height":1080,"primary":false,"builtin":false}]}'
    monitors = parse_native_displays(report)
    assert [(m.name, m.builtin, m.primary, m.x) for m in monitors] == [("display-1", True, True, 0), ("display-2", False, False, 2560)]
    assert display_topology(monitors) == "dual"
    assert parse_native_displays('{"error":"display probe unsupported on this system"}') is None
    assert parse_native_displays("x" * 70000) is None


def test_a_missing_native_probe_leaves_the_fallback(monkeypatch):
    from app.desktop import native_displays

    monkeypatch.setattr(native_displays, "find_binary", lambda profile: None)
    assert native_displays.native_monitors("windows") is None


def test_macos_profiler_tells_the_internal_panel():
    import json

    from app.desktop.monitors import parse_macos_displays

    payload = json.dumps({"SPDisplaysDataType": [{"spdisplays_ndrvs": [
        {"_name": "Color LCD", "_spdisplays_resolution": "2560 x 1600", "spdisplays_main": "spdisplays_yes", "spdisplays_connection_type": "spdisplays_internal"},
        {"_name": "TV", "_spdisplays_resolution": "1920 x 1080"},
    ]}]})
    assert [(m.name, m.builtin) for m in parse_macos_displays(payload)] == [("Color LCD", True), ("TV", False)]
