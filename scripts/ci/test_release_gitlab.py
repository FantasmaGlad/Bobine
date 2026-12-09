import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location("release_gitlab", Path(__file__).with_name("release-gitlab.py"))
release_gitlab = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release_gitlab)


class ReleaseGitlabTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.files = Path(directory.name)
        (self.files / "SHA256SUMS").write_text("sums")
        (self.files / "Bobine-6.0.0.apk").write_bytes(b"apk")
        patcher = mock.patch.dict(os.environ, {"GITLAB_TOKEN": "t", "TITLE": "Bobine 6.0.0", "NOTES": "## Changes\n- one\n"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_main(self, existing):
        calls = []

        def call(method, url, data=None, content_type="application/json"):
            calls.append((method, url, data))
            if method == "POST":
                body = json.loads(data)
                return {"tag_name": body["tag_name"], "assets": body["assets"]}
            return None

        with mock.patch.object(release_gitlab, "exists", side_effect=lambda url: url in existing), \
                mock.patch.object(release_gitlab, "call", side_effect=call), \
                mock.patch.object(release_gitlab, "remove_older") as remove_older, \
                mock.patch.object(sys, "argv", ["release-gitlab.py", "V6.0.0", str(self.files)]), \
                mock.patch("builtins.print"):
            release_gitlab.main()
        remove_older.assert_called_once_with("V6.0.0")
        return calls

    def test_package_files_go_to_the_version_without_its_prefix(self):
        url = release_gitlab.package_url("V6.0.0", "Bobine Setup.exe")
        self.assertTrue(url.endswith("/packages/generic/bobine/6.0.0/Bobine%20Setup.exe"))

    def test_notes_keep_the_body_and_point_to_github_and_the_key(self):
        text = release_gitlab.notes("V6.0.0", "## Changes\n")
        self.assertTrue(text.startswith("## Changes"))
        self.assertIn("https://github.com/FantasmaGlad/Bobine/releases/tag/V6.0.0", text)
        self.assertIn("https://packages.bobine.fit/bobine.gpg", text)

    def test_notes_carry_no_horizontal_rule(self):
        text = release_gitlab.notes("V6.0.0", "## Changes\n")
        self.assertNotIn("---", text)
        self.assertTrue(text.startswith("## Changes\n\nMirror of "))

    def test_every_file_is_uploaded_then_linked_from_the_release(self):
        tag = f"{release_gitlab.API}/repository/tags/V6.0.0"
        calls = self.run_main({tag})
        puts = [url for method, url, _ in calls if method == "PUT"]
        self.assertEqual(puts, [release_gitlab.package_url("V6.0.0", name) for name in ("Bobine-6.0.0.apk", "SHA256SUMS")])
        release = json.loads(calls[-1][2])
        self.assertEqual(release["name"], "Bobine 6.0.0")
        self.assertEqual([link["url"] for link in release["assets"]["links"]], puts)

    def test_a_release_already_on_gitlab_gets_its_title_and_notes_again_without_any_upload(self):
        url = f"{release_gitlab.API}/releases/V6.0.0"
        calls = self.run_main({url})
        self.assertEqual([(method, target) for method, target, _ in calls], [("PUT", url)])
        update = json.loads(calls[0][2])
        self.assertEqual(update["name"], "Bobine 6.0.0")
        self.assertTrue(update["description"].startswith("## Changes"))
        self.assertNotIn("assets", update)

    def test_only_stable_tags_older_than_the_current_one_are_old(self):
        tags = ["V5.2.2", "V6.0.0", "V6.0.10", "V7.0.0", "V7.1.0", "canary", "beta", "V6.0", "v5.0.0"]
        self.assertEqual(release_gitlab.older_than("V6.0.2", tags), ["V5.2.2", "V6.0.0"])
        self.assertEqual(release_gitlab.older_than("V5.2.2", tags), [])

    def test_older_releases_and_their_packages_leave_gitlab_and_the_current_one_stays(self):
        calls = []

        def call(method, url, data=None, content_type="application/json"):
            calls.append((method, url))
            if "/releases?" in url:
                return [{"tag_name": tag} for tag in ("V7.0.0", "V6.0.0", "V5.2.2")]
            if "/packages?" in url:
                return [{"id": 3, "name": "bobine", "version": "7.0.0"}, {"id": 2, "name": "bobine", "version": "6.0.0"},
                        {"id": 1, "name": "bobine", "version": "5.2.2"}, {"id": 9, "name": "other", "version": "1.0.0"}]
            return None

        with mock.patch.object(release_gitlab, "call", side_effect=call), mock.patch("builtins.print"):
            release_gitlab.remove_older("V7.0.0")
        deleted = [url.removeprefix(release_gitlab.API) for method, url in calls if method == "DELETE"]
        self.assertEqual(deleted, ["/releases/V6.0.0", "/releases/V5.2.2", "/packages/2", "/packages/1"])

    def test_a_missing_tag_stops_before_any_upload(self):
        with mock.patch.object(release_gitlab, "TAG_POLL_SECONDS", 0), \
                mock.patch.object(release_gitlab, "call") as call, self.assertRaises(SystemExit):
            with mock.patch.object(release_gitlab, "exists", return_value=False), \
                    mock.patch.object(sys, "argv", ["release-gitlab.py", "V6.0.0", str(self.files)]):
                release_gitlab.main()
        call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
