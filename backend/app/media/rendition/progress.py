"""Exécution de ffmpeg avec suivi de progression."""
import logging
import queue
import subprocess
import threading
import time
from collections import deque

from app.media.ffmpeg_binaries import (
    is_missing_tool_error,
    media_subprocess_kwargs,
    missing_tool_error,
    with_nostdin,
)
from app.process.priority import background_priority_popen_kwargs, lower_process_priority
from app.utils.executors import media_executor
from app.media.probe.limits import FFMPEG_NORMALIZE_TIMEOUT_SECONDS, FFMPEG_STALL_TIMEOUT_SECONDS, FFMPEG_STDERR_TAIL_CHARS

logger = logging.getLogger(__name__)

_UPDATE_INTERVAL_SECONDS = 0.5
_CHECK_INTERVAL_SECONDS = 1.0
_STDERR_CHUNK_CHARS = 4096


def _spawn(cmd: list[str]) -> subprocess.Popen:
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1,
                                **media_subprocess_kwargs(), **background_priority_popen_kwargs())
    except OSError as err:
        if is_missing_tool_error(err):
            logger.error(f"ffmpeg ne peut pas être lancé ({cmd[0]}) : {err}")
            raise missing_tool_error("ffmpeg", err) from err
        raise
    lower_process_priority(proc.pid)
    return proc


def _close(stream) -> None:
    if stream:
        try:
            stream.close()
        except Exception as exc:
            logger.debug("ffmpeg : %s", exc)


class _Tail:
    def __init__(self, limit: int) -> None:
        self.limit, self.size = limit, 0
        self.chunks: deque[str] = deque()

    def add(self, chunk: str) -> None:
        self.chunks.append(chunk)
        self.size += len(chunk)
        while self.size > self.limit and len(self.chunks) > 1:
            self.size -= len(self.chunks.popleft())

    def text(self) -> str:
        return "".join(self.chunks)[-self.limit:]


def _drain_stderr(proc: subprocess.Popen, tail: _Tail) -> threading.Thread:
    def read() -> None:
        try:
            if proc.stderr:
                for chunk in iter(lambda: proc.stderr.read(_STDERR_CHUNK_CHARS), ""):
                    tail.add(chunk)
        except Exception as exc:
            logger.debug("ffmpeg : %s", exc)
        finally:
            _close(proc.stderr)

    thread = threading.Thread(target=read, daemon=True)
    thread.start()
    return thread


def _pump_stdout(proc: subprocess.Popen, lines: queue.Queue) -> None:
    def read() -> None:
        try:
            for line in proc.stdout:
                lines.put(line)
        except Exception as exc:
            logger.debug("ffmpeg : %s", exc)
        finally:
            lines.put(None)

    threading.Thread(target=read, daemon=True).start()


class _Progress:
    def __init__(self, job_id: str | None, duration: float | None, update) -> None:
        self.job_id, self.duration, self.update = job_id, duration, update
        self.speed: str | None = None
        self.last = 0.0
        self.position: int | None = None

    def _eta(self, done: float) -> int | None:
        if not (self.speed and self.speed.endswith("x")):
            return None
        try:
            factor = float(self.speed[:-1])
        except ValueError:
            return None
        return max(0, int((self.duration - done) / factor)) if factor > 0.05 else None

    def advanced(self, line: str) -> bool:
        """Vrai si la ligne fait avancer l'encodage ; avant la première position, toute ligne compte."""
        if not line.startswith("out_time_us="):
            return self.position is None
        try:
            position = int(line.split("=", 1)[1].strip())
        except ValueError:
            return self.position is None
        moved = self.position is None or position > self.position
        self.position = position if self.position is None else max(self.position, position)
        return moved

    def feed(self, line: str) -> None:
        if line.startswith("speed="):
            self.speed = line.split("=", 1)[1].strip()
        elif line.startswith("out_time_us=") and time.time() - self.last >= _UPDATE_INTERVAL_SECONDS:
            self.last = time.time()
            try:
                done = int(line.split("=", 1)[1].strip()) / 1_000_000.0
                percent = eta = None
                if self.duration and self.duration > 0:
                    percent = round(min(99.0, done / self.duration * 100.0), 1)
                    eta = self._eta(done)
                self.update(self.job_id, progress_percent=percent, eta_seconds=eta, speed=self.speed)
            except Exception as exc:
                logger.debug("run_ffmpeg_with_progress : %s", exc)
        elif line == "progress=end":
            self.update(self.job_id, progress_percent=100.0, eta_seconds=0)


def _stop(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=1.0)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def _follow(proc: subprocess.Popen, job_id: str | None, progress: _Progress, is_cancelled) -> None:
    from app.imports.import_jobs import JobCancelledError

    if proc.stdout is None:
        return
    lines: queue.Queue = queue.Queue()
    _pump_stdout(proc, lines)
    advanced_at = time.monotonic()
    while True:
        stalled = time.monotonic() - advanced_at
        if stalled >= FFMPEG_STALL_TIMEOUT_SECONDS:
            _stop(proc)
            raise TimeoutError(f"FFmpeg n'avance plus depuis {FFMPEG_STALL_TIMEOUT_SECONDS}s")
        try:
            line = lines.get(timeout=min(_CHECK_INTERVAL_SECONDS, FFMPEG_STALL_TIMEOUT_SECONDS - stalled))
        except queue.Empty:
            line = ""
        if is_cancelled(job_id):
            _stop(proc)
            raise JobCancelledError(f"Job {job_id} annulé par l'utilisateur")
        if line is None:
            return
        line = line.strip()
        if line and progress.advanced(line):
            advanced_at = time.monotonic()
        if line:
            progress.feed(line)


def _record_speed(encoder_name: str | None, duration: float | None, elapsed: float, width, height) -> None:
    if duration and duration > 0 and encoder_name and elapsed > 0:
        from app.media.rendition.encode_speed_stats import record_speed_sample, resolution_bucket

        record_speed_sample(encoder_name, resolution_bucket(width, height), duration / elapsed)


def run_ffmpeg_with_progress(
    cmd: list[str],
    job_id: str | None,
    duration_seconds: float | None,
    timeout: int = FFMPEG_NORMALIZE_TIMEOUT_SECONDS,
    encoder_name: str | None = None,
    width: int | None = None,
    height: int | None = None,
) -> tuple[int, str]:
    """Exécute FFmpeg en sous-processus Popen avec télémétrie en direct, arrêté s'il n'avance plus ; un encodage à la fois."""
    from app.imports.import_jobs import JobCancelledError, is_job_cancelled

    full_cmd = with_nostdin(cmd)
    if "-progress" not in full_cmd:
        full_cmd.extend(["-progress", "pipe:1", "-nostats"])
    with media_executor.heavy_lane:
        if is_job_cancelled(job_id):
            raise JobCancelledError(f"Job {job_id} annulé avant le démarrage de FFmpeg")
        return _encode(full_cmd, job_id, duration_seconds, timeout, encoder_name, width, height)


def _encode(full_cmd: list[str], job_id: str | None, duration_seconds: float | None, timeout: int,
            encoder_name: str | None, width: int | None, height: int | None) -> tuple[int, str]:
    from app.imports.import_jobs import JobCancelledError, is_job_cancelled, register_job_process, unregister_job_process, update_job

    proc = _spawn(full_cmd)
    if job_id:
        register_job_process(job_id, proc)
    tail = _Tail(FFMPEG_STDERR_TAIL_CHARS)
    reader = _drain_stderr(proc, tail)
    start_time = time.time()
    try:
        _follow(proc, job_id, _Progress(job_id, duration_seconds, update_job), is_job_cancelled)
        proc.wait(timeout=max(1.0, float(timeout - (time.time() - start_time))))
    except subprocess.TimeoutExpired:
        _stop(proc)
        raise TimeoutError(f"Délai dépassé ({timeout}s) pour FFmpeg")
    finally:
        if job_id:
            unregister_job_process(job_id)
        _close(proc.stdout)
        reader.join(timeout=1.0)
    if proc.returncode != 0:
        if is_job_cancelled(job_id):
            raise JobCancelledError(f"Job {job_id} annulé par l'utilisateur")
        return proc.returncode, tail.text()
    _record_speed(encoder_name, duration_seconds, time.time() - start_time, width, height)
    return 0, tail.text()
