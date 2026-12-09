#!/usr/bin/env python3
"""Build bobine-media for the host, check it, and stage it in a directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]


def smoke(binary, timeout=5.0):
    """Start the executable, require a v1 `hello` answer, then a clean exit on EOF."""
    process = subprocess.Popen([str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    answers = queue.Queue()
    threading.Thread(target=lambda: answers.put(process.stdout.readline()), daemon=True).start()
    try:
        process.stdin.write(b'{"jsonrpc":"2.0","id":1,"method":"hello","params":{}}\n')
        process.stdin.flush()
        try:
            line = answers.get(timeout=timeout)
        except queue.Empty:
            raise RuntimeError("no answer to hello before the deadline") from None
        reply = json.loads(line)
        result = reply.get("result", {})
        if reply.get("id") != 1 or result.get("protocol_version") != 1:
            raise RuntimeError(f"unexpected hello answer: {reply}")
        process.stdin.close()
        if process.wait(timeout=timeout) != 0:
            raise RuntimeError(f"exit status {process.returncode} after EOF")
        return result
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stdout.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", type=Path, help="start this executable, check hello and exit on EOF, print the summary")
    parser.add_argument("--dest", type=Path, help="existing directory that receives the executable")
    args = parser.parse_args()
    if args.check is not None:
        hello = smoke(args.check)
        print(json.dumps({"path": str(args.check), "bytes": args.check.stat().st_size, "protocol_version": hello["protocol_version"],
                          "binary_version": hello["binary_version"], "formats": hello["formats"]}, indent=2))
        return
    if args.dest is None or not args.dest.is_dir():
        parser.error("--dest must be an existing directory (or use --check)")
    manifest = ROOT / "native" / "media" / "Cargo.toml"
    subprocess.run(["cargo", "build", "--release", "--locked", "--manifest-path", str(manifest)], check=True, timeout=1800)
    built = ROOT / "native" / "target" / "release" / ("bobine-media.exe" if os.name == "nt" else "bobine-media")
    if not built.is_file():
        sys.exit(f"Executable not found: {built}")
    staged = args.dest / built.name
    shutil.copy2(built, staged)
    staged.chmod(0o755)
    hello = smoke(staged)
    summary = {"path": str(staged), "bytes": staged.stat().st_size, "sha256": hashlib.sha256(staged.read_bytes()).hexdigest(),
               "protocol_version": hello["protocol_version"], "binary_version": hello["binary_version"], "formats": hello["formats"]}
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
