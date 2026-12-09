import importlib.util
import io
import struct
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("check_elf_alignment", Path(__file__).with_name("check-elf-alignment.py"))
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


def elf64(*aligns, loads_only=True):
    header = bytearray(64)
    header[:7] = b"\x7fELF\x02\x01\x01"
    struct.pack_into("<Q", header, 0x20, 64)
    struct.pack_into("<HH", header, 0x36, 56, len(aligns) + 1)
    body = struct.pack("<IIQQQQQQ", 6, 0, 0, 0, 0, 0, 0, 8)
    for align in aligns:
        body += struct.pack("<IIQQQQQQ", 1, 5, 0, 0, 0, 0, 0, align)
    return bytes(header) + body


def elf32(*aligns):
    header = bytearray(52)
    header[:7] = b"\x7fELF\x01\x01\x01"
    struct.pack_into("<I", header, 0x1C, 52)
    struct.pack_into("<HH", header, 0x2A, 32, len(aligns))
    body = b"".join(struct.pack("<IIIIIIII", 1, 0, 0, 0, 0, 0, 5, align) for align in aligns)
    return bytes(header) + body


def run(argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = checker.main(argv)
    return code, out.getvalue()


class AlignmentTests(unittest.TestCase):
    def test_alignments_read_from_elf64_and_elf32(self):
        self.assertEqual(checker.load_alignments(elf64(16384, 65536)), [16384, 65536])
        self.assertEqual(checker.load_alignments(elf32(4096)), [4096])

    def test_16_kib_threshold(self):
        self.assertTrue(checker.is_aligned([16384, 65536]))
        self.assertFalse(checker.is_aligned([16384, 4096]))
        self.assertFalse(checker.is_aligned([20000]))

    def test_invalid_file(self):
        for data in (b"MZ", elf64()[:10] + b"\x03" + elf64()[11:]):
            with self.assertRaises((ValueError, struct.error)):
                checker.load_alignments(data)

    def make_apk(self, libs):
        path = Path(self.tmp.name) / "app.apk"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("classes.dex", b"dex")
            for name, data in libs.items():
                archive.writestr(name, data)
        return path

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_aligned_arm64_apk_passes(self):
        apk = self.make_apk({
            "lib/arm64-v8a/libpython3.13.so": elf64(16384),
            "lib/arm64-v8a/libffmpeg.so": elf64(65536),
            "lib/arm64-v8a/libffprobe.so": elf64(16384),
        })
        code, out = run(["--apk", str(apk)])
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("alignés sur 16 Kio"), 3)

    def test_arm64_apk_with_a_4_kib_library_fails_and_names_it(self):
        apk = self.make_apk({"lib/arm64-v8a/libffmpeg.so": elf64(4096), "lib/arm64-v8a/libffprobe.so": elf64(16384)})
        code, out = run(["--apk", str(apk)])
        self.assertEqual(code, 1)
        self.assertIn("arm64-v8a/libffmpeg.so", out)
        self.assertIn("4096", out)

    def test_32_bit_and_emulator_abis_are_reported_without_failure(self):
        apk = self.make_apk({
            "lib/arm64-v8a/libffmpeg.so": elf64(16384),
            "lib/armeabi-v7a/libffmpeg.so": elf32(4096),
            "lib/x86_64/libpython3.13.so": elf64(4096),
        })
        code, out = run(["--apk", str(apk)])
        self.assertEqual(code, 0, out)
        self.assertIn("::notice::armeabi-v7a/libffmpeg.so", out)
        code, _ = run(["--apk", str(apk), "--enforce-abi", "arm64-v8a", "--enforce-abi", "x86_64"])
        self.assertEqual(code, 1)

    def test_apk_without_library_fails(self):
        self.assertEqual(run(["--apk", str(self.make_apk({}))])[0], 1)

    def test_jnilibs_folder(self):
        root = Path(self.tmp.name) / "jniLibs"
        (root / "arm64-v8a").mkdir(parents=True)
        (root / "arm64-v8a" / "libbobine_media.so").write_bytes(elf64(16384))
        self.assertEqual(run(["--dir", str(root)])[0], 0)
        (root / "arm64-v8a" / "libffmpeg.so").write_bytes(elf64(4096))
        self.assertEqual(run(["--dir", str(root)])[0], 1)


if __name__ == "__main__":
    unittest.main()
