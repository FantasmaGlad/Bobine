import asyncio
import hashlib
from pathlib import Path

import pytest

from app.updates import orchestrator as orch
from app.updates.signature import release

FIXTURES = Path(__file__).parent / "fixtures"
FOLDER = "https://github.com/FantasmaGlad/Bobine/releases/download/V7.0.0"
APK = f"{FOLDER}/Bobine-7.0.0.apk"
APK_DIGEST = "95216c1fe8f383ec9a66942e24d63c1fffbbecaffae1bb8e52066fe55b2537be"


def _serve(monkeypatch, checksums: bytes, signature: bytes) -> list[tuple[str, int]]:
    files = {f"{FOLDER}/SHA256SUMS": checksums, f"{FOLDER}/SHA256SUMS.asc": signature}
    requests: list[tuple[str, int]] = []

    def fetch(url: str, limit: int) -> bytes:
        requests.append((url, limit))
        return files[url]

    monkeypatch.setattr(release, "fetch_release_file", fetch)
    return requests


@pytest.fixture
def published(monkeypatch):
    return _serve(monkeypatch, (FIXTURES / "SHA256SUMS").read_bytes(), (FIXTURES / "SHA256SUMS.asc").read_bytes())


def test_the_signed_digest_of_an_artifact_is_returned(published):
    assert release.signed_asset_digest(APK, f"sha256:{APK_DIGEST}") == f"sha256:{APK_DIGEST}"
    assert published == [
        (f"{FOLDER}/SHA256SUMS", release.CHECKSUMS_MAX_BYTES),
        (f"{FOLDER}/SHA256SUMS.asc", release.SIGNATURE_MAX_BYTES),
    ]


def test_the_signed_digest_stands_alone_when_the_api_gives_none(published):
    assert release.signed_asset_digest(APK, None) == f"sha256:{APK_DIGEST}"


def test_an_api_digest_that_differs_from_the_signed_one_is_refused(published):
    with pytest.raises(release.SignatureRefused):
        release.signed_asset_digest(APK, "sha256:" + "0" * 64)


def test_an_artifact_missing_from_the_signed_list_is_refused(published):
    with pytest.raises(release.SignatureRefused):
        release.signed_asset_digest(f"{FOLDER}/Bobine-6.0.0.apk", None)


def test_a_percent_encoded_artifact_name_is_looked_up_decoded(monkeypatch):
    _serve(monkeypatch, (FIXTURES / "SHA256SUMS").read_bytes(), (FIXTURES / "SHA256SUMS.asc").read_bytes())
    assert release.signed_asset_digest(f"{FOLDER}/Bobine%2D7.0.0.apk", None) == f"sha256:{APK_DIGEST}"


def test_tampered_checksums_are_refused(monkeypatch):
    forged = (FIXTURES / "SHA256SUMS").read_bytes().replace(APK_DIGEST.encode(), hashlib.sha256(b"forged").hexdigest().encode())
    _serve(monkeypatch, forged, (FIXTURES / "SHA256SUMS.asc").read_bytes())
    with pytest.raises(release.SignatureRefused):
        release.signed_asset_digest(APK, None)


@pytest.mark.parametrize("signature", [b"", b"\xff\xfe", b"-----BEGIN PGP SIGNATURE-----\n\n!!\n-----END PGP SIGNATURE-----\n"])
def test_an_unreadable_signature_is_refused(monkeypatch, signature):
    _serve(monkeypatch, (FIXTURES / "SHA256SUMS").read_bytes(), signature)
    with pytest.raises(release.SignatureRefused):
        release.signed_asset_digest(APK, None)


def test_the_bounds_follow_the_format_limits():
    assert release.CHECKSUMS_MAX_BYTES == 1000 * (64 + 2 + 255 + 1)
    assert release.SIGNATURE_MAX_BYTES > (FIXTURES / "SHA256SUMS.asc").stat().st_size


class _Handler:
    async_completion = False

    def __init__(self, required: bool):
        self.release_signature_required = required
        self.applied: list[str | None] = []

    def apply_update(self, target_tag, download_url, asset_digest, report):
        self.applied.append(asset_digest)


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    saved = dict(orch._state)
    monkeypatch.setattr(orch, "_status_file_path", lambda: tmp_path / "update_status.json")
    monkeypatch.setattr(orch.ws_manager, "broadcast", lambda payload: asyncio.sleep(0))

    def run(handler: _Handler, digest: str | None) -> dict:
        monkeypatch.setattr(orch, "get_profile_handler", lambda: handler)
        asyncio.run(orch.run_update_pipeline("V7.0.0", APK, digest, "manual"))
        return orch.get_status()

    yield run
    orch._state.clear()
    orch._state.update(saved)


def test_the_pipeline_hands_the_signed_digest_to_the_handler(published, pipeline):
    handler = _Handler(required=True)
    assert pipeline(handler, None)["step"] == "done"
    assert handler.applied == [f"sha256:{APK_DIGEST}"]


def test_the_pipeline_fails_without_installing_when_the_signature_is_refused(monkeypatch, pipeline):
    _serve(monkeypatch, b"", (FIXTURES / "SHA256SUMS.asc").read_bytes())
    handler = _Handler(required=True)
    status = pipeline(handler, f"sha256:{APK_DIGEST}")
    assert (status["step"], status["error"], handler.applied) == ("failed", release.REFUSED, [])


def test_a_profile_that_relies_on_its_own_package_signature_skips_the_check(monkeypatch, pipeline):
    monkeypatch.setattr(release, "fetch_release_file", lambda url, limit: pytest.fail("no checksum download expected"))
    handler = _Handler(required=False)
    assert pipeline(handler, f"sha256:{APK_DIGEST}")["step"] == "done"
    assert handler.applied == [f"sha256:{APK_DIGEST}"]


def test_only_the_android_profile_skips_the_check():
    from app.host.deployment_profiles import android, linux_desktop, macos, windows
    assert not android.AndroidHandler.release_signature_required
    assert all(
        handler.release_signature_required
        for handler in (linux_desktop.LinuxDesktopHandler, macos.MacOSHandler, windows.WindowsHandler)
    )
