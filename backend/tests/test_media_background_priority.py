import os

os.environ["BOBINE_DATABASE_URL"] = "sqlite:///data/test_database.db"

import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app.utils import ffmpeg_binaries
from app.videos import storyboard

pytestmark = pytest.mark.skipif(os.name == "nt", reason="priorité POSIX lue par os.nice dans un faux ffmpeg")


def _fake_ffmpeg(tmp_path: Path, body: str) -> tuple[list[str], Path]:
    report = tmp_path / "report"
    source = tmp_path / "fake_ffmpeg.py"
    source.write_text(f"import os, sys, time\nREPORT = {str(report)!r}\n{body}\n")
    script = tmp_path / "ffmpeg"
    script.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{source}" "$@"\n')
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return [str(script), "-i", "entree"], report


WAIT_FOR_LOWER = """deadline = time.monotonic() + 2
while os.nice(0) < 10 and time.monotonic() < deadline:
    time.sleep(0.01)
open(REPORT, 'w').write(str(os.nice(0)))"""


def test_le_profil_bureau_lance_ffmpeg_en_priorite_de_fond(tmp_path, monkeypatch):
    monkeypatch.setattr("app.utils.deployment.get_deployment_profile", lambda: "linux-desktop")
    cmd, report = _fake_ffmpeg(tmp_path, WAIT_FOR_LOWER)
    assert ffmpeg_binaries.run_ffmpeg(cmd, 10, background=True).returncode == 0
    assert int(report.read_text()) >= 10


def test_le_profil_android_garde_la_priorite(tmp_path, monkeypatch):
    monkeypatch.setattr("app.utils.deployment.get_deployment_profile", lambda: "android")
    cmd, report = _fake_ffmpeg(tmp_path, WAIT_FOR_LOWER)
    assert ffmpeg_binaries.run_ffmpeg(cmd, 10, background=True).returncode == 0
    assert int(report.read_text()) == os.nice(0)


def test_un_depassement_de_delai_arrete_et_recupere_le_processus(tmp_path):
    cmd, report = _fake_ffmpeg(tmp_path, "open(REPORT, 'w').write(str(os.getpid()))\ntime.sleep(30)")
    started = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        ffmpeg_binaries.run_ffmpeg(cmd, 1, background=True)
    assert time.monotonic() - started < 10
    pid = int(report.read_text())
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return
    os.kill(pid, signal.SIGKILL)
    pytest.fail("ffmpeg arrêté mais non récupéré")


def test_un_echec_leve_l_erreur_demandee(tmp_path):
    cmd, _ = _fake_ffmpeg(tmp_path, "sys.stderr.write('Invalid data')\nsys.exit(3)")
    with pytest.raises(subprocess.CalledProcessError) as error:
        ffmpeg_binaries.run_ffmpeg(cmd, 10, check=True, background=True)
    assert error.value.returncode == 3 and error.value.stderr == "Invalid data"


def test_le_storyboard_demande_la_priorite_de_fond(tmp_path, monkeypatch):
    seen = {}

    def run(cmd, timeout, **options):
        seen.update(options)
        return subprocess.CompletedProcess(cmd, 1, "", "")

    monkeypatch.setattr(storyboard, "run_ffmpeg", run)
    monkeypatch.setattr(storyboard, "storyboard_dir", lambda video_id: tmp_path / str(video_id))
    storyboard.generate_storyboard(1, str(tmp_path / "source.mp4"), 120.0)
    assert seen.get("background") is True
