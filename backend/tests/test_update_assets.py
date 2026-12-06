import pytest

from app.updates import assets
from app.updates.assets import resolve_asset

RELEASE = [
    "Bobine-7.0.0.apk", "Bobine-TV-7.0.0.apk",
    "Bobine-7.0.0.dmg", "Bobine-Intel-7.0.0.dmg",
    "Bobine-Setup-7.0.0-x64.exe", "Bobine-Setup-7.0.0-arm64.exe",
    "bobine_7.0.0_amd64.deb", "bobine_7.0.0_arm64.deb",
    "bobine-7.0.0-1.x86_64.rpm", "bobine-7.0.0-1.aarch64.rpm",
    "SHA256SUMS",
]


def _release(names):
    return {"assets": [
        {"name": name, "browser_download_url": f"https://example.invalid/{name}", "size": index + 1, "digest": f"sha256:{index}"}
        for index, name in enumerate(names)
    ]}


@pytest.mark.parametrize(("profile", "options", "expected"), [
    ("android", {}, "Bobine-7.0.0.apk"),
    ("android", {"variant": "mobile"}, "Bobine-7.0.0.apk"),
    ("android", {"variant": "tv"}, "Bobine-TV-7.0.0.apk"),
    ("android", {"variant": "tv", "arch": "x86_64"}, "Bobine-TV-7.0.0.apk"),
    ("macos", {"arch": "arm64"}, "Bobine-7.0.0.dmg"),
    ("macos", {"arch": "x86_64"}, "Bobine-Intel-7.0.0.dmg"),
    ("windows", {"arch": "x86_64"}, "Bobine-Setup-7.0.0-x64.exe"),
    ("windows", {"arch": "arm64"}, "Bobine-Setup-7.0.0-arm64.exe"),
    ("linux-desktop", {"arch": "x86_64", "linux_ext": ".deb"}, "bobine_7.0.0_amd64.deb"),
    ("linux-desktop", {"arch": "arm64", "linux_ext": ".deb"}, "bobine_7.0.0_arm64.deb"),
    ("linux-desktop", {"arch": "x86_64", "linux_ext": ".rpm"}, "bobine-7.0.0-1.x86_64.rpm"),
    ("linux-desktop", {"arch": "arm64", "linux_ext": ".rpm"}, "bobine-7.0.0-1.aarch64.rpm"),
    ("linux-desktop", {"arch": "arm64", "linux_ext": ".pkg.tar.zst"}, None),
    ("raspberry", {}, None),
])
def test_the_asset_follows_profile_variant_and_architecture(profile, options, expected):
    found = resolve_asset(profile, _release(RELEASE), **options)
    assert found["asset_name"] == expected
    assert (found["download_url"] is None) == (expected is None)


def test_the_running_architecture_is_used_when_none_is_given(monkeypatch):
    monkeypatch.setattr(assets, "detect_cpu_arch", lambda: "arm64")
    assert resolve_asset("windows", _release(RELEASE))["asset_name"] == "Bobine-Setup-7.0.0-arm64.exe"
    assert resolve_asset("macos", _release(RELEASE))["asset_name"] == "Bobine-7.0.0.dmg"
    assert resolve_asset("linux-desktop", _release(RELEASE), linux_ext=".deb")["asset_name"] == "bobine_7.0.0_arm64.deb"


def test_a_single_installer_is_taken_only_when_the_architecture_was_detected(monkeypatch):
    monkeypatch.setattr(assets, "detect_cpu_arch", lambda: "arm64")
    release = _release(["Bobine-Setup-7.0.0-x64.exe"])
    assert resolve_asset("windows", release)["asset_name"] == "Bobine-Setup-7.0.0-x64.exe"
    assert resolve_asset("windows", release, arch="arm64")["asset_name"] is None


def test_an_installer_without_architecture_suits_x86_only():
    release = _release(["Bobine-Setup-7.0.0.exe"])
    assert resolve_asset("windows", release, arch="x86_64")["asset_name"] == "Bobine-Setup-7.0.0.exe"
    assert resolve_asset("windows", release, arch="arm64")["asset_name"] is None


def test_macos_never_falls_back_to_the_other_architecture():
    assert resolve_asset("macos", _release(["Bobine-7.0.0.dmg"]), arch="x86_64")["asset_name"] is None
    assert resolve_asset("macos", _release(["Bobine-Intel-7.0.0.dmg"]), arch="arm64")["asset_name"] is None


def test_an_empty_release_yields_no_asset():
    empty = {"download_url": None, "asset_name": None, "asset_size": None, "asset_digest": None}
    assert resolve_asset("windows", None) == empty
    assert resolve_asset("windows", {"assets": []}) == empty
    assert resolve_asset("android", {"assets": [{"name": None}]}) == empty


def test_the_asset_carries_its_address_size_and_digest():
    assert resolve_asset("android", _release(RELEASE), variant="tv") == {
        "download_url": "https://example.invalid/Bobine-TV-7.0.0.apk", "asset_name": "Bobine-TV-7.0.0.apk",
        "asset_size": 2, "asset_digest": "sha256:1",
    }
