import asyncio
import json
from unittest.mock import MagicMock, patch

import pytest

from app.api.routes.updates import check_updates
from app.database import SessionLocal
from app.updates import github

pytestmark = pytest.mark.usefixtures("own_database")

DOWNLOADS = "https://github.com/FantasmaGlad/Bobine/releases/download/V9.9.9"
RELEASE = {
    "tag_name": "V9.9.9",
    "name": "Bobine V9.9.9",
    "body": "Release notes test",
    "published_at": "2026-09-06T12:00:00Z",
    "html_url": "https://github.com/FantasmaGlad/Bobine/releases/tag/V9.9.9",
    "assets": [
        {"name": name, "size": size, "browser_download_url": f"{DOWNLOADS}/{name}"}
        for name, size in (
            ("Bobine-Setup-9.9.9.exe", 65000000),
            ("bobine_9.9.9_amd64.deb", 48000000),
            ("Bobine-9.9.9.dmg", 55000000),
            ("Bobine-Intel-9.9.9.dmg", 56000000),
        )
    ],
}


@pytest.fixture(autouse=True)
def _no_cached_release():
    saved = dict(github.RELEASE_CACHE)
    github.RELEASE_CACHE.clear()
    yield
    github.RELEASE_CACHE.clear()
    github.RELEASE_CACHE.update(saved)


def _check() -> dict:
    with SessionLocal() as db:
        return asyncio.run(check_updates(db=db))


def test_an_unreachable_github_is_reported_offline():
    with patch("urllib.request.urlopen", side_effect=OSError("Offline")):
        answer = _check()
    assert answer["online"] is False and answer["error_code"] == "offline"
    assert answer["download_url"] is None
    assert "deployment_profile" in answer and "can_auto_apply" in answer


@pytest.mark.parametrize("profile, arch, auto_apply, asset", [
    ("windows", "x86_64", True, "Bobine-Setup-9.9.9.exe"),
    ("linux-desktop", "x86_64", True, "bobine_9.9.9_amd64.deb"),
    ("macos", "arm64", False, "Bobine-9.9.9.dmg"),
    ("macos", "x86_64", False, "Bobine-Intel-9.9.9.dmg"),
])
def test_the_offered_asset_follows_the_profile_and_architecture(profile, arch, auto_apply, asset):
    response = MagicMock()
    response.status = 200
    response.read.return_value = json.dumps(RELEASE).encode("utf-8")
    response.__enter__.return_value = response
    with patch("urllib.request.urlopen", return_value=response), \
         patch.dict("os.environ", {"BOBINE_CPU_ARCH": arch}), \
         patch("app.api.routes.updates.get_deployment_profile", return_value=profile), \
         patch("app.api.routes.updates.get_profile_handler") as handler:
        handler.return_value.can_auto_apply.return_value = auto_apply
        handler.return_value.is_store_managed.return_value = False
        answer = _check()
    assert answer["online"] is True and answer["has_update"] is True
    assert bool(answer["can_auto_apply"]) is auto_apply
    assert answer["asset_name"] == asset
    assert answer["download_url"] == f"{DOWNLOADS}/{asset}"
