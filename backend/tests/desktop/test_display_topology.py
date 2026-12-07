from app.desktop.monitors import Monitor, display_topology, external_monitors, parse_xrandr_listmonitors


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


def test_an_event_wakes_the_watcher_and_a_change_is_confirmed_quickly():
    import threading

    from app.desktop.displays import DisplayWatcher

    readings = [[_monitor("eDP-1", True, True)], [_monitor("eDP-1", True, True), _monitor("HDMI-1")]]
    current = {"value": readings[0]}
    seen = []
    done = threading.Event()

    def on_change(monitors):
        seen.append(len(monitors))
        if len(seen) == 2:
            done.set()

    events = {}

    def watch(callback):
        events["notify"] = callback
        return None

    watcher = DisplayWatcher(on_change, list_fn=lambda: current["value"], interval=60.0, watch_fn=watch)
    watcher.start()
    try:
        assert done.wait(0.1) is False
        for _ in range(30):
            if seen:
                break
            threading.Event().wait(0.05)
        current["value"] = readings[1]
        events["notify"]()
        assert done.wait(3.0)
        assert seen == [1, 2]
    finally:
        watcher.stop()
        watcher.join(2)
