import os

os.environ["BOBINE_DATABASE_URL"] = "sqlite:///data/test_database.db"

import signal
import stat
import sys
import threading
import time
from pathlib import Path

import pytest

from app.utils.video_utils import progress

pytestmark = pytest.mark.skipif(os.name == "nt", reason="faux ffmpeg en script exécutable POSIX")

RUN_LIMIT_SECONDS = 20


def _fake_ffmpeg(tmp_path: Path, body: str) -> tuple[list[str], Path]:
    pid_file = tmp_path / "pid"
    source = tmp_path / "fake_ffmpeg.py"
    source.write_text(f"import os, sys, time\nopen({str(pid_file)!r}, 'w').write(str(os.getpid()))\n{body}\n")
    script = tmp_path / "ffmpeg"
    script.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{source}" "$@"\n')
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return [str(script), "-i", "entree", "sortie.mp4"], pid_file


def _run(cmd: list[str]) -> dict:
    outcome: dict = {}

    def target() -> None:
        try:
            outcome["result"] = progress.run_ffmpeg_with_progress(cmd, None, 60.0)
        except BaseException as exc:
            outcome["error"] = exc

    thread = threading.Thread(target=target, daemon=True)
    started = time.monotonic()
    thread.start()
    thread.join(RUN_LIMIT_SECONDS)
    outcome["elapsed"] = time.monotonic() - started
    outcome["finished"] = not thread.is_alive()
    return outcome


def _reaped(pid_file: Path) -> bool:
    pid = int(pid_file.read_text())
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    os.kill(pid, signal.SIGKILL)
    return False


def test_un_ffmpeg_muet_est_arrete_et_recupere(tmp_path, monkeypatch):
    monkeypatch.setattr(progress, "FFMPEG_STALL_TIMEOUT_SECONDS", 1)
    cmd, pid_file = _fake_ffmpeg(tmp_path, "time.sleep(30)")
    outcome = _run(cmd)
    assert outcome["finished"] and outcome["elapsed"] < 10
    assert isinstance(outcome.get("error"), TimeoutError)
    assert _reaped(pid_file)


def test_un_ffmpeg_qui_n_avance_plus_est_arrete(tmp_path, monkeypatch):
    monkeypatch.setattr(progress, "FFMPEG_STALL_TIMEOUT_SECONDS", 1)
    body = "while True:\n    print('out_time_us=1000\\nprogress=continue', flush=True)\n    time.sleep(0.1)"
    cmd, pid_file = _fake_ffmpeg(tmp_path, body)
    outcome = _run(cmd)
    assert outcome["finished"] and outcome["elapsed"] < 10
    assert isinstance(outcome.get("error"), TimeoutError)
    assert _reaped(pid_file)


def test_un_ffmpeg_qui_avance_n_est_pas_coupe(tmp_path, monkeypatch):
    monkeypatch.setattr(progress, "FFMPEG_STALL_TIMEOUT_SECONDS", 1)
    body = "for step in range(1, 26):\n    print(f'out_time_us={step * 100000}', flush=True)\n    time.sleep(0.1)\nprint('progress=end', flush=True)"
    cmd, _ = _fake_ffmpeg(tmp_path, body)
    outcome = _run(cmd)
    assert outcome["finished"] and "error" not in outcome
    assert outcome["result"][0] == 0


def test_la_sortie_d_erreur_est_bornee_a_sa_fin(tmp_path):
    body = "sys.stderr.write('x' * (5 * 1024 * 1024))\nsys.stderr.write('\\nderniere ligne utile\\n')\nsys.exit(1)"
    cmd, _ = _fake_ffmpeg(tmp_path, body)
    outcome = _run(cmd)
    assert outcome["finished"]
    code, stderr = outcome["result"]
    assert code == 1
    assert len(stderr) <= progress.FFMPEG_STDERR_TAIL_CHARS
    assert stderr.endswith("derniere ligne utile\n")
