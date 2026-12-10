"""Choice of the artifact of a release from the profile, the variant and the architecture."""
from typing import Any


ASSET_EXTENSION_BY_PROFILE = {
    "windows": ".exe",
    "linux-desktop": ".deb",
    "macos": ".dmg",
    "android": ".apk",
}


def asset_matches_variant(name: str, variant: str | None) -> bool:
    """Android publishes two APKs per release (`Bobine-<v>.apk` for phone and tablet, `Bobine-TV-<v>.apk` for Android TV, different `applicationId`)."""
    is_tv = "-tv-" in name or name.startswith("bobine-tv")
    return is_tv if variant == "tv" else not is_tv


def detect_cpu_arch() -> str:
    """Normalize the current CPU architecture to `'arm64'` or `'x86_64'`."""
    import os
    import platform

    machine = (os.environ.get("BOBINE_CPU_ARCH") or platform.machine() or "").strip().lower()
    if machine in ("aarch64", "arm64", "armv8l", "armv8b"):
        return "arm64"
    return "x86_64"


def asset_matches_arch(name: str, arch: str) -> bool:
    """Tell apart the multi-architecture assets (`amd64`/`x86_64` against `arm64`/`aarch64`)."""
    has_arm = "arm64" in name or "aarch64" in name
    has_x86 = "amd64" in name or "x86_64" in name or "x64" in name
    if arch == "arm64":
        return has_arm
    return has_x86 or not has_arm


MACOS_INTEL_MARKER = "-intel-"


def asset_matches_macos_arch(name: str, arch: str) -> bool:
    """macOS publishes `Bobine-<v>.dmg` (Apple Silicon) and `Bobine-Intel-<v>.dmg` (x86_64)."""
    return (MACOS_INTEL_MARKER in name) == (arch == "x86_64")


def _name(asset: dict[str, Any]) -> str:
    return (asset.get("name") or "").lower()


def _extension(profile: str, linux_ext: str | None) -> str | None:
    if profile != "linux-desktop":
        return ASSET_EXTENSION_BY_PROFILE.get(profile)
    if linux_ext:
        return linux_ext
    from app.host.deployment_profiles.linux_desktop import detect_linux_package_format

    return detect_linux_package_format()


def _first(candidates: list[dict[str, Any]], arch: str | None) -> dict[str, Any] | None:
    return candidates[0]


def _by_cpu_arch(candidates: list[dict[str, Any]], arch: str | None) -> dict[str, Any] | None:
    effective_arch = arch or detect_cpu_arch()
    matched = next((asset for asset in candidates if asset_matches_arch(_name(asset), effective_arch)), None)
    if matched is None and arch is None and len(candidates) == 1:
        return candidates[0]
    return matched


def _by_macos_arch(candidates: list[dict[str, Any]], arch: str | None) -> dict[str, Any] | None:
    effective_arch = arch or detect_cpu_arch()
    return next((asset for asset in candidates if asset_matches_macos_arch(_name(asset), effective_arch)), None)


_SELECTION_BY_PROFILE = {"linux-desktop": _by_cpu_arch, "windows": _by_cpu_arch, "macos": _by_macos_arch}


def resolve_asset(
    profile: str,
    release_data: dict[str, Any] | None,
    variant: str | None = None,
    arch: str | None = None,
    linux_ext: str | None = None,
) -> dict[str, Any]:
    """Look for the asset that fits the current deployment profile among those of a GitHub release."""
    extension = _extension(profile, linux_ext)
    candidates = [
        asset for asset in (release_data or {}).get("assets") or []
        if extension and _name(asset).endswith(extension)
        and (profile != "android" or asset_matches_variant(_name(asset), variant))
    ]
    matched = _SELECTION_BY_PROFILE.get(profile, _first)(candidates, arch) if candidates else None
    return {
        "download_url": matched.get("browser_download_url") if matched else None,
        "asset_name": matched.get("name") if matched else None,
        "asset_size": matched.get("size") if matched else None,
        "asset_digest": matched.get("digest") if matched else None,
    }
