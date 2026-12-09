import pytest

from app.hardware.gpu import fallback

LAPTOP_LSPCI = (
    "00:00.0 Host bridge: Advanced Micro Devices, Inc. [AMD] Phoenix Root Complex\n"
    "03:00.0 VGA compatible controller: Advanced Micro Devices, Inc. [AMD/ATI] HawkPoint1 (rev 01)\n"
)


def _lspci(monkeypatch, listing):
    monkeypatch.setattr(fallback, "get_cpu_model_name", lambda: "AMD Ryzen 5 5600X 6-Core Processor")
    monkeypatch.setattr(fallback, "shutil_which", lambda command: command == "lspci")
    monkeypatch.setattr(fallback, "system_command", lambda *command: list(command))
    monkeypatch.setattr(fallback, "output", lambda command: listing)


def test_an_amd_card_is_not_named_after_its_vendor_tag(monkeypatch):
    _lspci(monkeypatch, LAPTOP_LSPCI)
    assert fallback.name() == "AMD HawkPoint1"


@pytest.mark.parametrize("line, expected", [
    ("Advanced Micro Devices, Inc. [AMD/ATI] Navi 23 [Radeon RX 6600/6600 XT/6600M] (rev c7)", "AMD Radeon RX 6600/6600 XT/6600M"),
    ("Intel Corporation Alder Lake-P GT2 [Iris Xe Graphics] (rev 0c)", "Intel Iris Xe Graphics"),
    ("Intel Corporation UHD Graphics 620 (rev 07)", "Intel Corporation UHD Graphics 620"),
    ("NVIDIA Corporation GP107 [GeForce GTX 1050 Ti] (rev a1)", "GeForce GTX 1050 Ti"),
    ("Red Hat, Inc. Virtio 1.0 GPU (rev 01)", "Red Hat, Inc. Virtio 1.0 GPU"),
])
def test_the_card_name_is_the_marketing_label_when_lspci_gives_one(line, expected):
    assert fallback._lspci_label(line) == expected


def test_a_listing_without_a_display_controller_gives_the_generic_name(monkeypatch):
    _lspci(monkeypatch, "00:00.0 Host bridge: Advanced Micro Devices, Inc. [AMD] Phoenix Root Complex\n")
    assert fallback.name() == "GPU Inconnu"
