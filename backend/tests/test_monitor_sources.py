import types

from app.desktop import monitors, native_displays


def implementation(order, probe):
    return types.SimpleNamespace(MONITOR_ORDER=order, SOURCE_LABEL="test", probe_monitors=lambda: probe)


def native(monkeypatch, value):
    monkeypatch.setattr(native_displays, "native_monitors", lambda label: value)


def test_native_first_keeps_an_empty_native_answer(monkeypatch):
    native(monkeypatch, [])
    assert monitors._first_answer(implementation(("native", "probe"), ["probe"])) == []


def test_native_first_falls_back_to_the_probe_when_native_fails(monkeypatch):
    native(monkeypatch, None)
    assert monitors._first_answer(implementation(("native", "probe"), ["probe"])) == ["probe"]


def test_probe_first_needs_a_screen_before_asking_native(monkeypatch):
    native(monkeypatch, ["native"])
    assert monitors._first_answer(implementation(("probe", "native"), [])) == ["native"]
    assert monitors._first_answer(implementation(("probe", "native"), ["probe"])) == ["probe"]


def test_no_answer_gives_no_screen(monkeypatch):
    native(monkeypatch, None)
    assert monitors._first_answer(implementation(("probe", "native"), [])) == []
    assert monitors._first_answer(implementation((), ["ignored"])) == []
