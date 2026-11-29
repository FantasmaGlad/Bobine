import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location("play_manifest", Path(__file__).with_name("check-play-manifest.py"))
play = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(play)

HEAD = '<manifest xmlns:android="http://schemas.android.com/apk/res/android"><uses-permission android:name="android.permission.INTERNET" />'


class PlayManifestTests(unittest.TestCase):
    def check(self, body):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "AndroidManifest.xml"
            path.write_text(HEAD + body + "</manifest>", encoding="utf-8")
            return play.problems(path)

    def test_a_clean_manifest_passes(self):
        self.assertEqual(self.check('<application><receiver android:name=".Boot" /></application>'), [])

    def test_the_install_permission_is_refused(self):
        found = self.check('<uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />')
        self.assertEqual(found, ["permission android.permission.REQUEST_INSTALL_PACKAGES"])

    def test_the_other_permissions_of_the_direct_variant_are_allowed(self):
        found = self.check('<uses-permission android:name="android.permission.WRITE_SECURE_SETTINGS" />'
                           '<application><receiver android:name=".Admin" android:permission="android.permission.BIND_DEVICE_ADMIN" /></application>')
        self.assertEqual(found, [])

    def test_the_command_fails_on_a_forbidden_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "AndroidManifest.xml"
            path.write_text(HEAD + '<uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" /></manifest>', encoding="utf-8")
            self.assertEqual(play.main([str(path)]), 1)


if __name__ == "__main__":
    unittest.main()
