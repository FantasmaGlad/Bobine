from types import SimpleNamespace

import pytest

from app.hardware.memory import android, info, linux

LAPTOP_UDEVADM = (
    "P: /devices/virtual/dmi/id\n"
    "E: MEMORY_ARRAY_NUM_DEVICES=4\n"
    "E: MEMORY_DEVICE_0_FORM_FACTOR=Other\n"
    "E: MEMORY_DEVICE_0_TYPE=LPDDR5\n"
    "E: MEMORY_DEVICE_0_TYPE_DETAIL=Synchronous Unbuffered (Unregistered)\n"
    "E: MEMORY_DEVICE_0_SPEED_MTS=7500\n"
    "E: MEMORY_DEVICE_0_MANUFACTURER=Hynix\n"
    "E: MEMORY_DEVICE_0_CONFIGURED_SPEED_MTS=6400\n"
)
LAPTOP_MEMORY = {"brand": "Hynix", "type": "LPDDR5", "freq": "7500 MHz"}
TELEVISION_PROPERTIES = {"ro.soc.model": "AMLS905D3", "ro.board.platform": "sabrina"}


def _udevadm(monkeypatch, stdout, returncode=0):
    monkeypatch.setattr(linux, "system_command", lambda *command: list(command))
    monkeypatch.setattr(linux, "subprocess", SimpleNamespace(run=lambda command, **options: SimpleNamespace(returncode=returncode, stdout=stdout)))


def test_the_laptop_memory_is_read_from_udevadm(monkeypatch):
    _udevadm(monkeypatch, LAPTOP_UDEVADM)
    assert linux.read() == LAPTOP_MEMORY


@pytest.mark.parametrize("stdout, returncode, expected", [
    (LAPTOP_UDEVADM, 1, {}),
    ("E: MEMORY_DEVICE_0_MANUFACTURER=Not Specified\nE: MEMORY_DEVICE_0_TYPE=Unknown\nE: MEMORY_DEVICE_0_SPEED_MTS=0\n", 0, {}),
    ("E: MEMORY_DEVICE_0_MANUFACTURER=Unknown\nE: MEMORY_DEVICE_1_MANUFACTURER=Micron\n", 0, {"brand": "Micron"}),
    ("E: MEMORY_DEVICE_0_TYPE_DETAIL=Synchronous\nE: MEMORY_DEVICE_0_TYPE=DDR4\n", 0, {"type": "DDR4"}),
])
def test_blank_and_failed_udevadm_readings_are_dropped(monkeypatch, stdout, returncode, expected):
    _udevadm(monkeypatch, stdout, returncode)
    assert linux.read() == expected


@pytest.mark.parametrize("properties, expected", [
    (TELEVISION_PROPERTIES, {}),
    ({"ro.soc.model": "SM8650"}, {"type": "LPDDR5X", "freq": "8533 MT/s"}),
    ({"ro.soc.model": "SM8450", "ro.boot.dram_type": "lpddr4"}, {"type": "LPDDR5", "freq": "6400 MT/s"}),
    ({"ro.boot.ddr_type": "lpddr4x"}, {"type": "LPDDR4X"}),
])
def test_the_android_memory_comes_from_the_system_properties(monkeypatch, properties, expected):
    monkeypatch.setattr(android, "_get_android_prop", lambda name: properties.get(name, ""))
    assert android.read() == expected


def _sources(monkeypatch, platforms, commands, readings):
    monkeypatch.setitem(info._HARDWARE_CACHE, "ram_info", None)
    monkeypatch.setattr(info, "detected", lambda: platforms)
    monkeypatch.setattr(info, "shutil_which", lambda command: command in commands)
    for module, reading in readings.items():
        monkeypatch.setattr(module, "read", reading)


def test_the_laptop_memory_label_needs_no_second_source(monkeypatch):
    def unexpected():
        raise AssertionError("dmidecode lu alors que udevadm a tout donné")

    _sources(monkeypatch, ["linux"], {"udevadm", "dmidecode"}, {info.linux: lambda: dict(LAPTOP_MEMORY), info.dmidecode: unexpected})
    assert info.get_ram_info() == {**LAPTOP_MEMORY, "model_label": "Hynix LPDDR5 7500 MHz"}


def test_the_television_memory_has_only_a_generic_label(monkeypatch):
    _sources(monkeypatch, ["android", "linux"], set(), {info.android: lambda: {}})
    assert info.get_ram_info() == {"brand": None, "type": None, "freq": None, "model_label": "RAM Système"}


def test_a_second_source_only_fills_what_the_first_left_empty(monkeypatch):
    _sources(monkeypatch, ["linux"], {"udevadm", "dmidecode"}, {
        info.linux: lambda: {"brand": "Hynix"}, info.dmidecode: lambda: {"brand": "Autre", "type": "DDR5", "freq": "5600 MHz"},
    })
    assert info.get_ram_info() == {"brand": "Hynix", "type": "DDR5", "freq": "5600 MHz", "model_label": "Hynix DDR5 5600 MHz"}


def test_a_failing_source_is_skipped(monkeypatch):
    def broken():
        raise OSError("udevadm absent")

    _sources(monkeypatch, ["linux"], {"udevadm", "dmidecode"}, {info.linux: broken, info.dmidecode: lambda: {"type": "DDR4"}})
    assert info.get_ram_info() == {"brand": None, "type": "DDR4", "freq": None, "model_label": "DDR4"}
