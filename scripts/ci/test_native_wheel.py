import importlib.util
import io
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "android" / "scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("native_wheel", SCRIPTS / "native_wheel.py")
native_wheel = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(native_wheel)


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
    "demo-1.0/LICENSE": b"license",
    "demo-1.0/Cargo.toml": b"[package]\n",
    "demo-1.0/python/demo/__init__.py": b"VALUE = 1\n",
    "demo-1.0/python/demo/py.typed": b"",
    "demo-1.0/python/demo/_demo/__init__.pyi": b"",
    "demo-1.0/../outside.py": b"",
})


class NativeWheelTests(unittest.TestCase):
    def test_platform_tag_names_interpreter_api_and_abi(self):
        self.assertEqual(native_wheel.platform_tag("3.13", "arm64-v8a", 34), "cp313-cp313-android_34_arm64_v8a")
        self.assertEqual(native_wheel.platform_tag("3.11", "armeabi-v7a", 34), "cp311-cp311-android_34_armeabi_v7a")

    def test_source_is_unpacked_under_the_work_directory_only(self):
        with tempfile.TemporaryDirectory() as work:
            source = native_wheel.unpack(SOURCE, "demo", "1.0", Path(work))
            files = sorted(str(path.relative_to(work)) for path in Path(work).rglob("*") if path.is_file())
        self.assertEqual(source, Path(work) / "source")
        self.assertEqual(files, [
            "source/Cargo.toml",
            "source/LICENSE",
            "source/PKG-INFO",
            "source/python/demo/__init__.py",
            "source/python/demo/_demo/__init__.pyi",
            "source/python/demo/py.typed",
        ])

    def test_wheel_holds_the_extension_sources_and_metadata(self):
        tag = native_wheel.platform_tag("3.13", "x86_64", 34)
        with tempfile.TemporaryDirectory() as work:
            source = native_wheel.unpack(SOURCE, "demo", "1.0", Path(work))
            entries = native_wheel.wheel_entries(source, b"\x7fELF", "demo", "1.0", tag)
        self.assertEqual(sorted(entries), [
            "demo-1.0.dist-info/METADATA",
            "demo-1.0.dist-info/WHEEL",
            "demo-1.0.dist-info/licenses/LICENSE",
            "demo/__init__.py",
            "demo/_demo.so",
            "demo/py.typed",
        ])
        self.assertEqual(entries["demo/_demo.so"], b"\x7fELF")
        self.assertIn(b"Root-Is-Purelib: false", entries["demo-1.0.dist-info/WHEEL"])
        self.assertIn(f"Tag: {tag}".encode(), entries["demo-1.0.dist-info/WHEEL"])

    def test_unexpected_layout_is_refused(self):
        with tempfile.TemporaryDirectory() as work:
            source = native_wheel.unpack(sdist({"demo-1.0/PKG-INFO": b""}), "demo", "1.0", Path(work))
            with self.assertRaises(SystemExit):
                native_wheel.wheel_entries(source, b"", "demo", "1.0", "tag")

    def test_libpython_comes_from_the_abi_of_the_target_archive(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / "target.zip"
            with zipfile.ZipFile(target, "w") as archive:
                archive.writestr("jniLibs/x86_64/libpython3.13.so", b"python")
            lib_dir = native_wheel.unpack_libpython(target, "3.13", "x86_64", Path(work))
            self.assertEqual((lib_dir / "libpython3.13.so").read_bytes(), b"python")
            with self.assertRaises(SystemExit):
                native_wheel.unpack_libpython(target, "3.13", "arm64-v8a", Path(work))

    def test_pyo3_configuration_links_the_shared_libpython(self):
        with tempfile.TemporaryDirectory() as work:
            lines = native_wheel.pyo3_config("3.11", "armeabi-v7a", Path("/libs"), Path(work)).read_text().splitlines()
        self.assertIn("version=3.11", lines)
        self.assertIn("lib_name=python3.11", lines)
        self.assertIn("lib_dir=/libs", lines)
        self.assertIn("pointer_width=32", lines)
        self.assertIn("shared=true", lines)


if __name__ == "__main__":
    unittest.main()
