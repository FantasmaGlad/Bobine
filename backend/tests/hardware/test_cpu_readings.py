import io
from types import SimpleNamespace

import pytest

from app.hardware.cpu import android, linux, load

LAPTOP_STAT_BEFORE = "cpu  3425827 58801 1420782 159251402 93700 0 119999 0 8786 0\n"
LAPTOP_STAT_AFTER = "cpu  3425847 58842 1420834 159254682 93725 0 120004 0 8786 0\n"
TELEVISION_STAT = "cpu  367263 7515 193868 1474040 3846 50664 8921 0 0 0\n"
TELEVISION_LOADAVG = "0.94 1.19 1.37 1/1640 5952\n"
LAPTOP_CPUINFO = "processor\t: 0\nvendor_id\t: AuthenticAMD\nmodel name\t: AMD Ryzen 7 8840U w/ Radeon 780M Graphics\n"
TELEVISION_CPUINFO = "processor\t: 0\nmodel name\t: ARMv8 Processor rev 0 (v8l)\nBogoMIPS\t: 48.00\n"
TELEVISION_PROPERTIES = {"ro.soc.model": "AMLS905D3", "ro.board.platform": "sabrina"}


def _files(monkeypatch, module, contents, cores=4):
    def read(path, *args, **kwargs):
        if path not in contents:
            raise FileNotFoundError(path)
        return io.StringIO(contents[path])

    monkeypatch.setattr(module, "open", read, raising=False)
    monkeypatch.setattr(module, "os", SimpleNamespace(path=SimpleNamespace(exists=contents.__contains__), cpu_count=lambda: cores))


def test_two_stat_readings_give_the_share_of_busy_time(monkeypatch):
    _files(monkeypatch, load, {"/proc/stat": LAPTOP_STAT_BEFORE})
    first, state = load._from_proc_stat(100.0, (0.0, 0.0, 0.0))
    assert first is None and state == (100.0, 164379297.0, 159345102.0)
    _files(monkeypatch, load, {"/proc/stat": LAPTOP_STAT_AFTER})
    assert load._from_proc_stat(102.0, state) == (3.4, (102.0, 164382720.0, 159348407.0))


def test_a_stat_reading_counts_io_wait_as_idle(monkeypatch):
    _files(monkeypatch, load, {"/proc/stat": TELEVISION_STAT})
    assert load._from_proc_stat(5.0, (0.0, 0.0, 0.0)) == (None, (5.0, 2106117.0, 1477886.0))


def test_a_stat_file_without_the_total_line_gives_nothing(monkeypatch):
    _files(monkeypatch, load, {"/proc/stat": "cpu0 1 2 3 4\n"})
    assert load._from_proc_stat(5.0, (0.0, 0.0, 0.0)) is None


def test_the_load_average_is_spread_over_the_cores(monkeypatch):
    _files(monkeypatch, load, {"/proc/loadavg": TELEVISION_LOADAVG}, cores=4)
    assert load._from_loadavg(7.0, (0.0, 0.0, 0.0)) == (23.5, (7.0, 0.0, 0.0))
    _files(monkeypatch, load, {"/proc/loadavg": "9.50 1.19 1.37 1/1640 5952\n"}, cores=4)
    assert load._from_loadavg(7.0, (0.0, 0.0, 0.0))[0] == 100.0


def test_the_load_is_measured_once_per_window_and_falls_to_the_next_source(monkeypatch):
    clock = iter([100.0, 100.5, 102.0])
    monkeypatch.setattr(load, "time", SimpleNamespace(time=lambda: next(clock)))
    monkeypatch.setattr(load, "_LAST_CPU_TIMES", (0.0, 0.0, 0.0))
    monkeypatch.setattr(load, "_LAST_SMOOTH_CPU_PCT", 0.0)
    _files(monkeypatch, load, {"/proc/loadavg": TELEVISION_LOADAVG}, cores=4)
    assert load.get_cpu_percent() == 23.5
    _files(monkeypatch, load, {"/proc/loadavg": "2.00 1.19 1.37 1/1640 5952\n"}, cores=4)
    assert load.get_cpu_percent() == 23.5
    assert load.get_cpu_percent() == 50.0


@pytest.mark.parametrize("cpuinfo, expected", [
    (LAPTOP_CPUINFO, "AMD Ryzen 7 8840U w/ Radeon 780M Graphics"),
    (TELEVISION_CPUINFO, "ARMv8 Processor rev 0 (v8l)"),
    ("Processor\t: aarch64\nHardware\t: Amlogic\n", "Amlogic"),
    ("processor\t: 0\nBogoMIPS\t: 48.00\n", ""),
])
def test_the_processor_name_comes_from_cpuinfo(monkeypatch, cpuinfo, expected):
    _files(monkeypatch, linux, {"/proc/cpuinfo": cpuinfo})
    assert linux.cpu_name() == expected


def test_a_machine_without_cpuinfo_has_no_name(monkeypatch):
    _files(monkeypatch, linux, {})
    assert linux.cpu_name() == ""


@pytest.mark.parametrize("properties, soc_files, expected", [
    (TELEVISION_PROPERTIES, {}, "SoC AMLS905D3"),
    ({"ro.soc.model": "SM8650"}, {}, "Qualcomm Snapdragon 8 Gen 3"),
    ({"ro.soc.model": "SM9999"}, {}, "Qualcomm Snapdragon (SM9999)"),
    ({"ro.soc.model": "MT9999"}, {}, "MediaTek Dimensity (MT9999)"),
    ({"ro.board.platform": "kona"}, {}, "Qualcomm Snapdragon 865"),
    ({"ro.soc.model": "QCS1"}, {"/sys/devices/soc0/family": "Snapdragon\n"}, "Qualcomm Snapdragon (QCS1)"),
    ({}, {"/sys/devices/soc0/machine": "ZUMA\n"}, "Google Tensor G3"),
    ({}, {}, ""),
])
def test_the_android_processor_name_comes_from_the_system_properties(monkeypatch, properties, soc_files, expected):
    monkeypatch.setattr(android, "_get_android_prop", lambda name: properties.get(name, ""))
    _files(monkeypatch, android, soc_files)
    assert android.cpu_name() == expected
