"""Build a pure Python wheel from a source distribution verified by SHA-256."""

import argparse
import base64
import hashlib
import io
import tarfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

SOURCE_URL = "https://files.pythonhosted.org/packages/source/{0}/{1}/{1}-{2}.tar.gz"
MAX_SDIST_BYTES = 16 * 1024 * 1024
COMPILED_SOURCES = (".c", ".pxd", ".pyx", ".so")
FIXED_TIME = (1980, 1, 1, 0, 0, 0)
PURE_TAG = "py3-none-any"


def download(name: str, version: str, sha256: str) -> bytes:
    url = SOURCE_URL.format(name[0], name, version)
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read(MAX_SDIST_BYTES + 1)
    if len(data) > MAX_SDIST_BYTES:
        raise SystemExit(f"{name} {version}: source distribution over {MAX_SDIST_BYTES} bytes")
    digest = hashlib.sha256(data).hexdigest()
    if digest != sha256:
        raise SystemExit(f"{name} {version}: sha256 {digest}, expected {sha256}")
    return data


def relative(member: tarfile.TarInfo, prefix: PurePosixPath) -> PurePosixPath | None:
    path = PurePosixPath(member.name)
    if not member.isfile() or ".." in path.parts or path.is_absolute():
        return None
    try:
        return path.relative_to(prefix)
    except ValueError:
        return None


def wheel_entries(sdist: bytes, name: str, version: str) -> dict[str, bytes]:
    root = PurePosixPath(f"{name}-{version}")
    dist_info = f"{name}-{version}.dist-info"
    entries: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(sdist), mode="r:gz") as archive:
        for member in archive.getmembers():
            inner = relative(member, root)
            if inner is None:
                continue
            content = archive.extractfile(member).read()
            if inner.parts[:2] == ("src", name) and inner.suffix not in COMPILED_SOURCES:
                entries[str(inner.relative_to("src"))] = content
            elif str(inner) == "PKG-INFO":
                entries[f"{dist_info}/METADATA"] = content
            elif str(inner) == "COPYING":
                entries[f"{dist_info}/licenses/COPYING"] = content
    if f"{dist_info}/METADATA" not in entries or f"{name}/__init__.py" not in entries:
        raise SystemExit(f"{name} {version}: unexpected source layout")
    entries[f"{dist_info}/WHEEL"] = wheel_metadata(PURE_TAG, purelib=True)
    return entries


def wheel_metadata(tag: str, purelib: bool) -> bytes:
    return (
        f"Wheel-Version: 1.0\nGenerator: bobine-wheel\nRoot-Is-Purelib: {str(purelib).lower()}\nTag: {tag}\n"
    ).encode()


def record(entries: dict[str, bytes], record_path: str) -> bytes:
    lines = []
    for path, content in sorted(entries.items()):
        digest = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).rstrip(b"=").decode()
        lines.append(f"{path},sha256={digest},{len(content)}")
    lines.append(f"{record_path},,")
    return ("\n".join(lines) + "\n").encode()


def write_wheel(entries: dict[str, bytes], name: str, version: str, out: Path, tag: str = PURE_TAG) -> Path:
    record_path = f"{name}-{version}.dist-info/RECORD"
    entries = {**entries, record_path: record(entries, record_path)}
    out.mkdir(parents=True, exist_ok=True)
    wheel = out / f"{name}-{version}-{tag}.whl"
    with zipfile.ZipFile(wheel, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in sorted(entries.items()):
            info = zipfile.ZipInfo(path, FIXED_TIME)
            info.external_attr = 0o644 << 16
            archive.writestr(info, content, zipfile.ZIP_DEFLATED)
    return wheel


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("version")
    parser.add_argument("sha256")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    sdist = download(args.name, args.version, args.sha256)
    print(write_wheel(wheel_entries(sdist, args.name, args.version), args.name, args.version, args.out))


if __name__ == "__main__":
    main()
