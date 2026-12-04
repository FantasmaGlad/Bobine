import hashlib
import importlib.util
import io
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

SPEC = importlib.util.spec_from_file_location(
    "pure_wheel", Path(__file__).resolve().parents[2] / "android" / "scripts" / "pure_wheel.py"
)
pure_wheel = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pure_wheel)


def sdist(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name, content in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


SOURCE = sdist({
    "demo-1.0/PKG-INFO": b"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n",
    "demo-1.0/COPYING": b"license",
    "demo-1.0/src/demo/__init__.py": b"VALUE = 1\n",
    "demo-1.0/src/demo/_cache.py": b"",
    "demo-1.0/src/demo/_cache.pxd": b"cdef",
    "demo-1.0/src/demo/py.typed": b"",
    "demo-1.0/tests/test_demo.py": b"",
    "demo-1.0/../outside.py": b"",
})


class PureWheelTests(unittest.TestCase):
    def test_wheel_holds_python_sources_and_metadata_only(self):
        entries = pure_wheel.wheel_entries(SOURCE, "demo", "1.0")
        self.assertEqual(sorted(entries), [
            "demo-1.0.dist-info/METADATA",
            "demo-1.0.dist-info/WHEEL",
            "demo-1.0.dist-info/licenses/COPYING",
            "demo/__init__.py",
            "demo/_cache.py",
            "demo/py.typed",
        ])
        self.assertIn(b"Tag: py3-none-any", entries["demo-1.0.dist-info/WHEEL"])

    def test_wheel_is_reproducible_and_recorded(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            builds = [
                pure_wheel.write_wheel(pure_wheel.wheel_entries(SOURCE, "demo", "1.0"), "demo", "1.0", Path(out))
                for out in (first, second)
            ]
            self.assertEqual(builds[0].read_bytes(), builds[1].read_bytes())
            with zipfile.ZipFile(builds[0]) as wheel:
                record = wheel.read("demo-1.0.dist-info/RECORD").decode()
        self.assertIn("demo/__init__.py,sha256=", record)
        self.assertTrue(record.endswith("demo-1.0.dist-info/RECORD,,\n"))

    def test_unexpected_layout_is_refused(self):
        with self.assertRaises(SystemExit):
            pure_wheel.wheel_entries(sdist({"demo-1.0/PKG-INFO": b""}), "demo", "1.0")

    def test_download_is_refused_on_a_digest_mismatch(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = SOURCE
        with mock.patch.object(pure_wheel.urllib.request, "urlopen", return_value=response):
            self.assertEqual(pure_wheel.download("demo", "1.0", hashlib.sha256(SOURCE).hexdigest()), SOURCE)
            with self.assertRaises(SystemExit):
                pure_wheel.download("demo", "1.0", "0" * 64)


if __name__ == "__main__":
    unittest.main()
