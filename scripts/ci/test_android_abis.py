import json
from pathlib import Path
import tempfile
import unittest

import android_abis


class AndroidAbisTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="bobine-abis-")
        self.addCleanup(self.temporary.cleanup)
        self.config = Path(self.temporary.name) / "toolchain.json"

    def write(self, abis):
        self.config.write_text(json.dumps({"abis": abis}), encoding="utf-8")

    def test_repository_registry_ships_chromebooks_and_keeps_arm(self):
        self.assertEqual(android_abis.abis_of(["mobile"]), ["arm64-v8a", "x86_64"])
        self.assertEqual(android_abis.abis_of(["tv"]), ["armeabi-v7a", "arm64-v8a"])
        self.assertEqual(android_abis.abis_of(android_abis.SHIPPED), ["armeabi-v7a", "arm64-v8a", "x86_64"])

    def test_emulator_abi_is_shipped_in_the_mobile_apk(self):
        self.assertLessEqual(set(android_abis.abis_of(["emulator"])), set(android_abis.abis_of(["mobile"])))

    def test_union_is_ordered_and_deduplicated(self):
        self.write({"mobile": ["x86_64", "arm64-v8a"], "tv": ["arm64-v8a"], "emulator": ["x86_64"]})
        self.assertEqual(android_abis.abis_of(["mobile", "tv"], self.config), ["arm64-v8a", "x86_64"])

    def test_invalid_registries_are_rejected(self):
        valid = {"mobile": ["arm64-v8a"], "tv": ["arm64-v8a"], "emulator": ["x86_64"]}
        for flavor, names in (("mobile", []), ("tv", ["arm64-v8a", "arm64-v8a"]), ("emulator", ["x86"]), ("mobile", "arm64-v8a")):
            with self.subTest(flavor=flavor, names=names):
                self.write({**valid, flavor: names})
                with self.assertRaises(ValueError):
                    android_abis.read_abis(self.config)
        self.write({"mobile": ["arm64-v8a"], "tv": ["arm64-v8a"]})
        with self.assertRaises(ValueError):
            android_abis.read_abis(self.config)

    def test_unknown_flavor_is_rejected(self):
        with self.assertRaises(KeyError):
            android_abis.abis_of(["wear"])


if __name__ == "__main__":
    unittest.main()
