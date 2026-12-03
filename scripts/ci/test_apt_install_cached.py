from pathlib import Path
import os
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("apt-install-cached.sh")


class AptCacheBoundTests(unittest.TestCase):
    def run_with_home(self, home, cache, bin_dir):
        env = {**os.environ, "HOME": home, "PATH": f"{bin_dir}:{os.environ['PATH']}"}
        return subprocess.run(["/bin/bash", str(SCRIPT), cache, "paquet"], env=env, capture_output=True, text=True)

    def test_a_cache_outside_home_is_refused_before_any_privileged_step(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as bin_dir:
            marker = Path(bin_dir) / "sudo-called"
            fake_sudo = Path(bin_dir) / "sudo"
            fake_sudo.write_text(f"#!/bin/sh\ntouch {marker}\nexit 1\n")
            fake_sudo.chmod(0o700)
            for cache in ("/", "/usr", home, f"{home}/../elsewhere"):
                result = self.run_with_home(home, cache, bin_dir)
                self.assertEqual(result.returncode, 2, cache)
                self.assertIn("hors du dossier personnel", result.stderr)
            self.assertFalse(marker.exists())

    def test_a_cache_under_home_reaches_the_install(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as bin_dir:
            marker = Path(bin_dir) / "sudo-called"
            fake_sudo = Path(bin_dir) / "sudo"
            fake_sudo.write_text(f"#!/bin/sh\ntouch {marker}\nexit 1\n")
            fake_sudo.chmod(0o700)
            result = self.run_with_home(home, f"{home}/debs", bin_dir)
            self.assertNotEqual(result.returncode, 2)
            self.assertTrue(marker.exists())


if __name__ == "__main__":
    unittest.main()
