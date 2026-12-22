import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

SPEC = importlib.util.spec_from_file_location("release_gitea", Path(__file__).with_name("release-gitea.py"))
release_gitea = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release_gitea)
API = release_gitea.API


class FakeGitea:
    def __init__(self, releases=(), tags=("V6.0.0",), corrupt=()):
        self.releases = [dict(release) for release in releases]
        self.tags, self.corrupt = tags, corrupt
        self.calls = []

    def call(self, method, url, data=None, content_type="application/json"):
        path = url.removeprefix(API)
        self.calls.append((method, path))
        if path == "/releases?limit=50":
            return [dict(release) for release in self.releases]
        if path.startswith("/tags/"):
            if path.removeprefix("/tags/") not in self.tags:
                raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
            return {}
        if "/assets?name=" in path:
            name = path.split("=", 1)[1]
            stored = b"" if name in self.corrupt else data
            return {"size": len(stored), "digest": "sha256:" + hashlib.sha256(stored).hexdigest()}
        if method == "POST":
            self.releases.append({"id": 90, **json.loads(data)})
            return self.releases[-1]
        release = next(one for one in self.releases if path == f"/releases/{one['id']}")
        if method == "DELETE":
            self.releases.remove(release)
            return None
        release.update(json.loads(data))
        return release


class ReleaseGiteaTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.files = Path(directory.name)
        (self.files / "SHA256SUMS").write_text("sums")
        (self.files / "Bobine Setup.exe").write_bytes(b"exe")
        patcher = mock.patch.dict(os.environ, {"GITEA_TOKEN": "t", "TITLE": "Bobine 6.0.0", "NOTES": "## Changes\n- one\n"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_main(self, server):
        with mock.patch.object(release_gitea, "call", side_effect=server.call), \
                mock.patch.object(sys, "argv", ["release-gitea.py", "V6.0.0", str(self.files)]), \
                mock.patch("builtins.print"):
            release_gitea.main()

    def test_notes_keep_the_body_and_point_to_github_and_the_key(self):
        text = release_gitea.notes("V6.0.0", "## Changes\n")
        self.assertTrue(text.startswith("## Changes\n\nMirror of "))
        self.assertIn("https://github.com/FantasmaGlad/Bobine/releases/tag/V6.0.0", text)
        self.assertIn("https://packages.bobine.fit/bobine.gpg", text)
        self.assertNotIn("---", text)

    def test_a_release_is_published_only_after_every_file(self):
        server = FakeGitea()
        self.run_main(server)
        self.assertEqual(server.calls[-4:], [
            ("POST", "/releases"),
            ("POST", "/releases/90/assets?name=Bobine%20Setup.exe"),
            ("POST", "/releases/90/assets?name=SHA256SUMS"),
            ("PATCH", "/releases/90")])
        self.assertEqual((server.releases[0]["name"], server.releases[0]["draft"]), ("Bobine 6.0.0", False))

    def test_a_file_stored_differently_leaves_the_release_unpublished(self):
        server = FakeGitea(releases=[{"id": 1, "tag_name": "V5.2.2", "draft": False}], corrupt=("SHA256SUMS",))
        with self.assertRaisesRegex(SystemExit, "SHA256SUMS differs on Gitea"):
            self.run_main(server)
        self.assertEqual([(one["tag_name"], one["draft"]) for one in server.releases], [("V5.2.2", False), ("V6.0.0", True)])

    def test_an_incomplete_copy_is_replaced(self):
        server = FakeGitea(releases=[{"id": 7, "tag_name": "V6.0.0", "draft": True}])
        self.run_main(server)
        self.assertIn(("DELETE", "/releases/7"), server.calls)
        self.assertEqual([(one["id"], one["draft"]) for one in server.releases], [(90, False)])

    def test_a_release_already_copied_gets_its_title_and_notes_again_without_any_upload(self):
        server = FakeGitea(releases=[{"id": 7, "tag_name": "V6.0.0", "draft": False}])
        self.run_main(server)
        self.assertEqual(server.calls, [("GET", "/releases?limit=50"), ("PATCH", "/releases/7")])
        self.assertTrue(server.releases[0]["body"].startswith("## Changes"))

    def test_only_stable_tags_older_than_the_current_one_are_old(self):
        tags = ["V5.2.2", "V6.0.0", "V6.0.10", "V7.0.0", "V7.1.0", "canary", "beta", "V6.0", "v5.0.0"]
        self.assertEqual(release_gitea.older_than("V6.0.2", tags), ["V5.2.2", "V6.0.0"])
        self.assertEqual(release_gitea.older_than("V5.2.2", tags), [])

    def test_older_releases_leave_gitea_after_the_new_one_is_published(self):
        server = FakeGitea(releases=[{"id": 1, "tag_name": "V5.2.2", "draft": False}, {"id": 2, "tag_name": "V7.0.0", "draft": False}])
        self.run_main(server)
        self.assertEqual(server.calls[-2:], [("PATCH", "/releases/90"), ("DELETE", "/releases/1")])
        self.assertEqual([one["tag_name"] for one in server.releases], ["V7.0.0", "V6.0.0"])

    def test_a_missing_tag_stops_before_any_write(self):
        server = FakeGitea(tags=())
        with self.assertRaises(urllib.error.HTTPError):
            self.run_main(server)
        self.assertEqual({method for method, _ in server.calls}, {"GET"})


if __name__ == "__main__":
    unittest.main()
