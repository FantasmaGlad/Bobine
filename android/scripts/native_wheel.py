"""Build the wheel of a PyO3 extension for one Android ABI from a source distribution verified by SHA-256."""

import argparse
import io
import os
import subprocess
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

from pure_wheel import download, relative, wheel_metadata, write_wheel

ABIS = {
    "arm64-v8a": ("aarch64-linux-android", "aarch64-linux-android", 64),
    "armeabi-v7a": ("armv7-linux-androideabi", "armv7a-linux-androideabi", 32),
    "x86_64": ("x86_64-linux-android", "x86_64-linux-android", 64),
}
PAGE_SIZE_FLAGS = "-C link-arg=-Wl,-z,max-page-size=16384 -C link-arg=-Wl,-z,common-page-size=16384"
BUILD_TIMEOUT = 3600
PYTHON_SOURCES = (".py", ".typed")


def platform_tag(python: str, abi: str, api: int) -> str:
    interpreter = "cp" + python.replace(".", "")
    return f"{interpreter}-{interpreter}-android_{api}_{abi.replace('-', '_')}"


def unpack(sdist: bytes, name: str, version: str, work: Path) -> Path:
    root = PurePosixPath(f"{name}-{version}")
    with tarfile.open(fileobj=io.BytesIO(sdist), mode="r:gz") as archive:
        for member in archive.getmembers():
            inner = relative(member, root)
            if inner is None:
                continue
            target = work / "source" / inner
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.extractfile(member).read())
    return work / "source"


def unpack_libpython(target_zip: Path, python: str, abi: str, work: Path) -> Path:
    library = f"jniLibs/{abi}/libpython{python}.so"
    lib_dir = work / "libpython"
    lib_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target_zip) as archive:
        if library not in archive.namelist():
            raise SystemExit(f"{target_zip.name}: no {library}")
        (lib_dir / f"libpython{python}.so").write_bytes(archive.read(library))
    return lib_dir


def pyo3_config(python: str, abi: str, lib_dir: Path, work: Path) -> Path:
    config = work / "pyo3-config.txt"
    config.write_text(
        "implementation=CPython\n"
        f"version={python}\n"
        "shared=true\n"
        "abi3=false\n"
        f"lib_name=python{python}\n"
        f"lib_dir={lib_dir}\n"
        f"pointer_width={ABIS[abi][2]}\n"
        "build_flags=\n"
        "suppress_build_script_link_lines=false\n"
    )
    return config


def run(command: list[str], env: dict[str, str] | None = None) -> None:
    subprocess.run(command, env=env, check=True, timeout=BUILD_TIMEOUT)


def compile_extension(source: Path, abi: str, api: int, config: Path, ndk: Path, toolchain: str, work: Path) -> Path:
    triple, clang, _ = ABIS[abi]
    tools = ndk / "toolchains" / "llvm" / "prebuilt" / "linux-x86_64" / "bin"
    linker = tools / f"{clang}{api}-clang"
    if not linker.is_file():
        raise SystemExit(f"Missing NDK linker: {linker}")
    key = triple.upper().replace("-", "_")
    env = {name: value for name, value in os.environ.items() if name not in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS")}
    env.update({
        "RUSTUP_TOOLCHAIN": toolchain,
        f"CARGO_TARGET_{key}_LINKER": str(linker),
        f"CARGO_TARGET_{key}_RUSTFLAGS": PAGE_SIZE_FLAGS,
        "CARGO_TARGET_DIR": str(work / "target"),
        "PYO3_CONFIG_FILE": str(config),
    })
    run(["rustup", "target", "add", triple], env)
    manifest = str(source / "Cargo.toml")
    run(["cargo", "build", "--manifest-path", manifest, "--release", "--locked", "--lib", "--target", triple], env)
    built = list((work / "target" / triple / "release").glob("lib_*.so"))
    if len(built) != 1:
        raise SystemExit(f"Expected one extension library, found {len(built)}")
    stripped = work / "extension.so"
    run([str(tools / "llvm-strip"), "--strip-unneeded", "-o", str(stripped), str(built[0])])
    return stripped


def wheel_entries(source: Path, extension: bytes, name: str, version: str, tag: str) -> dict[str, bytes]:
    dist_info = f"{name}-{version}.dist-info"
    package = source / "python" / name
    entries = {
        str(PurePosixPath(name) / path.relative_to(package).as_posix()): path.read_bytes()
        for path in sorted(package.rglob("*"))
        if path.is_file() and path.suffix in PYTHON_SOURCES
    }
    if f"{name}/__init__.py" not in entries:
        raise SystemExit(f"{name} {version}: unexpected source layout")
    entries[f"{name}/_{name}.so"] = extension
    entries[f"{dist_info}/METADATA"] = (source / "PKG-INFO").read_bytes()
    entries[f"{dist_info}/licenses/LICENSE"] = (source / "LICENSE").read_bytes()
    entries[f"{dist_info}/WHEEL"] = wheel_metadata(tag, purelib=False)
    return entries


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("version")
    parser.add_argument("sha256")
    parser.add_argument("out", type=Path)
    parser.add_argument("--python", required=True)
    parser.add_argument("--abi", required=True, choices=sorted(ABIS))
    parser.add_argument("--api", required=True, type=int)
    parser.add_argument("--target-zip", required=True, type=Path)
    parser.add_argument("--ndk", required=True, type=Path)
    parser.add_argument("--toolchain", required=True)
    parser.add_argument("--work", required=True, type=Path)
    args = parser.parse_args()
    work = args.work / f"{args.name}-{args.python}-{args.abi}"
    source = unpack(download(args.name, args.version, args.sha256), args.name, args.version, work)
    lib_dir = unpack_libpython(args.target_zip, args.python, args.abi, work)
    config = pyo3_config(args.python, args.abi, lib_dir, work)
    extension = compile_extension(source, args.abi, args.api, config, args.ndk, args.toolchain, work)
    tag = platform_tag(args.python, args.abi, args.api)
    entries = wheel_entries(source, extension.read_bytes(), args.name, args.version, tag)
    print(write_wheel(entries, args.name, args.version, args.out, tag))


if __name__ == "__main__":
    main()
