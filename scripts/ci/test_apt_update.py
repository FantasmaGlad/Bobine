from pathlib import Path
import os
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("apt-update.sh")
SOURCES = "etc/apt/sources.list.d/ubuntu.sources"
TEMPLATE = "etc/cloud/templates/sources.list.ubuntu.deb822.tmpl"
STANZA = "Types: deb\nURIs: mirror+file:/etc/apt/apt-mirrors.txt\nSuites: resolute\nComponents: main universe\n"


class AptUpdateTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.bin = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.calls = self.bin / "calls"
        sudo = self.bin / "sudo"
        sudo.write_text(f'#!/bin/sh\necho "$*" >> {self.calls}\n[ "$1" = cp ] && exec "$@"\nexit 0\n')
        sudo.chmod(0o700)

    def place(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def update(self, *arguments, options=""):
        env = {**os.environ, "APT_SYSROOT": str(self.root), "APT_OPTIONS": options, "PATH": f"{self.bin}:{os.environ['PATH']}"}
        return subprocess.run(["/bin/bash", str(SCRIPT), *arguments], env=env, capture_output=True, text=True)

    def recorded(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def test_empty_sources_are_restored_before_the_update(self):
        sources = self.place(SOURCES, "")
        self.place(TEMPLATE, STANZA)
        result = self.update("-qq")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sources.read_text(), STANZA)
        self.assertIn("::warning::", result.stdout)
        self.assertEqual([call.split()[0] for call in self.recorded()], ["cp", "apt-get"])

    def test_empty_sources_without_a_template_stop_before_the_update(self):
        self.place(SOURCES, "")
        result = self.update()
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::", result.stderr)
        self.assertEqual(self.recorded(), [])

    def test_filled_sources_are_left_alone(self):
        sources = self.place(SOURCES, STANZA)
        self.place(TEMPLATE, "Types: deb\n")
        self.assertEqual(self.update().returncode, 0)
        self.assertEqual(sources.read_text(), STANZA)
        self.assertEqual(self.recorded(), ["apt-get update"])

    def test_a_system_without_ubuntu_sources_only_updates(self):
        self.assertEqual(self.update().returncode, 0)
        self.assertEqual(self.recorded(), ["apt-get update"])

    def test_options_and_arguments_reach_apt(self):
        self.place(SOURCES, STANZA)
        self.update("-qq", options="-o Acquire::Retries=3")
        self.assertEqual(self.recorded(), ["apt-get -o Acquire::Retries=3 update -qq"])


if __name__ == "__main__":
    unittest.main()
