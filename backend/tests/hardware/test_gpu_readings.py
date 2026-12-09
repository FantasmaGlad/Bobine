from types import SimpleNamespace

import pytest

from app.hardware.gpu import android, drm, fallback, info

TELEVISION_SURFACEFLINGER = (
    " ------------RE GLES------------\n"
    "GLES: ARM, Mali-G31, OpenGL ES 3.2 v1.r47p0-01eac0.d11afc3fbb435b14fc71a93974557794\n"
)
LAPTOP_PROCESSOR = "AMD Ryzen 7 8840U w/ Radeon 780M Graphics"


def test_the_television_gpu_name_comes_from_surfaceflinger(monkeypatch):
    monkeypatch.setattr(android, "shutil_which", lambda command: command == "dumpsys")
    monkeypatch.setattr(android, "system_command", lambda *command: list(command))
    monkeypatch.setattr(android, "output", lambda command: TELEVISION_SURFACEFLINGER if command == ["dumpsys", "SurfaceFlinger"] else "")
    monkeypatch.setattr(android, "_get_android_prop", lambda name: "")
    assert android.name() == "ARM Mali-G31"


def test_an_android_without_a_gpu_reading_has_no_name(monkeypatch):
    monkeypatch.setattr(android, "shutil_which", lambda command: False)
    monkeypatch.setattr(android, "_get_android_prop", lambda name: "")
    assert android.name() is None


@pytest.mark.parametrize("model, expected", [("Adreno750v2", "Qualcomm Adreno 750"), ("7c", "Qualcomm 7c")])
def test_an_adreno_model_is_split_into_family_and_number(monkeypatch, model, expected):
    monkeypatch.setattr(android, "os", SimpleNamespace(path=SimpleNamespace(exists=lambda path: path.endswith("gpu_model"))))
    monkeypatch.setattr(android, "read_text", lambda path: model)
    assert android.name() == expected


@pytest.mark.parametrize("busy, expected", [("250 1000", 25.0), ("0 0", None), ("12", None)])
def test_the_adreno_load_is_the_busy_share_of_the_window(monkeypatch, busy, expected):
    monkeypatch.setattr(android, "os", SimpleNamespace(path=SimpleNamespace(exists=lambda path: True)))
    monkeypatch.setattr(android, "read_text", lambda path: busy)
    assert android.busy_percent() == expected


@pytest.mark.parametrize("kind, raw, expected", [
    ("gpu-0-usr", "41500", 41.5), ("gpuss-0", "38", 38.0), ("cpu-0-0", "41500", None), ("gpu-0-usr", "9000", None),
])
def test_only_a_plausible_gpu_zone_gives_a_temperature(monkeypatch, kind, raw, expected):
    monkeypatch.setattr(android, "glob", SimpleNamespace(glob=lambda pattern: ["/sys/class/thermal/thermal_zone3"]))
    monkeypatch.setattr(android, "os", SimpleNamespace(path=SimpleNamespace(exists=lambda path: True, join=lambda *parts: "/".join(parts))))
    monkeypatch.setattr(android, "read_text", lambda path: kind if path.endswith("/type") else raw)
    assert android.temperature() == expected


def test_the_laptop_gpu_name_comes_from_the_processor_name(monkeypatch):
    monkeypatch.setattr(fallback, "get_cpu_model_name", lambda: LAPTOP_PROCESSOR)
    monkeypatch.setattr(fallback, "shutil_which", lambda command: False)
    assert fallback.name() == "AMD Radeon 780M Graphics"


@pytest.mark.parametrize("processor, expected", [
    ("Intel(R) Core(TM) i5-8250U CPU @ 1.60GHz", "Intel HD/UHD Graphics"), ("ARMv8 Processor rev 0 (v8l)", "GPU Inconnu"),
])
def test_a_machine_without_a_gpu_reading_gets_a_generic_name(monkeypatch, processor, expected):
    monkeypatch.setattr(fallback, "get_cpu_model_name", lambda: processor)
    monkeypatch.setattr(fallback, "shutil_which", lambda command: False)
    assert fallback.name() == expected


@pytest.mark.parametrize("reading, expected", [("0\n", 0.0), ("37\n", 37.0), ("n/a\n", None)])
def test_the_drm_load_is_read_from_the_first_card(monkeypatch, reading, expected):
    monkeypatch.setattr(drm, "glob", SimpleNamespace(glob=lambda pattern: ["/sys/class/drm/card1/device/gpu_busy_percent"]))
    monkeypatch.setattr(drm, "read_text", lambda path: reading.strip())
    assert drm.busy_percent() == expected


def test_the_laptop_gpu_identity_is_assembled_from_its_readings(monkeypatch):
    monkeypatch.setitem(info._HARDWARE_CACHE, "gpu_name", None)
    monkeypatch.setattr(info, "detected", lambda: ["linux"])
    monkeypatch.setattr(info, "shutil_which", lambda command: False)
    monkeypatch.setattr(info.drm, "busy_percent", lambda: 37.0)
    monkeypatch.setattr(info.sensors, "temperature", lambda: 48.5)
    monkeypatch.setattr(info.fallback, "name", lambda: "AMD Radeon 780M Graphics")
    assert info.get_gpu_info() == ("AMD Radeon 780M Graphics", 37.0, 48.5)
