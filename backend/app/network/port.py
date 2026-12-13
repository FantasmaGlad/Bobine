"""Listen port of the backend: single resolution with a dynamic fallback, and publication of the port really used."""

import atexit
import json
import logging
import os
import signal
import socket
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from app.api.contract import DEFAULT_PORT
from app.network import prepare_listen_socket
from app.process.lifecycle import install_termination_handler, pid_alive
from app.utils import log_once

logger = logging.getLogger(__name__)

FALLBACK_SPAN = 10
STRICT_ENV = "BOBINE_PORT_STRICT"
RUNTIME_FILE_NAME = "backend-runtime.json"

_LISTEN_HOST = "0.0.0.0"

_active_port: int | None = None
_cleanup_hooks_installed = False


class PortUnavailableError(RuntimeError):
    """No usable listen port (preferred port taken in strict mode, or the system could not assign one)."""


def is_strict() -> bool:
    return os.environ.get(STRICT_ENV, "").strip().lower() in {"1", "true", "yes", "on"}


def preferred_port() -> int:
    """Preferred port: `settings.port` (`BOBINE_PORT`, `config.toml`), otherwise 1903."""
    try:
        from app.config import settings
        port = int(settings.port)
    except Exception as exc:
        log_once.failure(logger, "network:preferred-port", "Configured port unreadable (%s): port %d used", exc, DEFAULT_PORT)
        return DEFAULT_PORT
    log_once.recovered(logger, "network:preferred-port", "Configured port readable again")
    return port


def _can_bind(port: int, host: str = _LISTEN_HOST) -> bool:
    return _bind_error(port, host) is None


def _bind_error(port: int, host: str = _LISTEN_HOST) -> OSError | None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        prepare_listen_socket(sock)
        sock.bind((host, port))
        return None
    except OSError as exc:
        return exc
    finally:
        sock.close()


def _system_assigned_port(host: str = _LISTEN_HOST) -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])
    except OSError as exc:
        raise PortUnavailableError(
            f"Le système n'a pas pu attribuer de port d'écoute à Bobine : {exc}"
        ) from exc
    finally:
        sock.close()


def resolve_port(preferred: int | None = None, *, strict: bool | None = None) -> int:
    """Listen port to use: the preferred one when free; otherwise the next `FALLBACK_SPAN` ports, then a port assigned by the system."""
    wanted = preferred_port() if preferred is None else int(preferred)
    strict = is_strict() if strict is None else strict
    if not 1 <= wanted <= 65535:
        raise PortUnavailableError(
            f"Le port d'écoute {wanted} est invalide : indiquez une valeur entre 1 et 65535 "
            f"(BOBINE_PORT ou config.toml)."
        )

    error = _bind_error(wanted)
    if error is None:
        return wanted
    if strict:
        raise PortUnavailableError(
            f"Le port {wanted} est occupé ou inutilisable ({error}) et le repli est désactivé "
            f"({STRICT_ENV}=1). Libérez ce port ou changez-le avec BOBINE_PORT."
        )
    for candidate in range(wanted + 1, min(wanted + FALLBACK_SPAN, 65535) + 1):
        if _can_bind(candidate):
            return candidate
    return _system_assigned_port()


def runtime_dir() -> Path:
    """Folder of the runtime file: internal storage of the application on Android (also read by the Kotlin code), otherwise the data root."""
    from app.config import DATA_ROOT
    from app.paths import internal_root

    return internal_root() or DATA_ROOT


def runtime_file(directory: Path | str | None = None) -> Path:
    return (Path(directory) if directory is not None else runtime_dir()) / RUNTIME_FILE_NAME


def write_runtime_file(port: int, preferred: int | None = None, directory: Path | str | None = None) -> Path | None:
    """Write the runtime file (atomic replacement)."""
    preferred = preferred_port() if preferred is None else preferred
    payload = {
        "port": int(port),
        "pid": os.getpid(),
        "preferred": int(preferred),
        "fallback": int(port) != int(preferred),
        "started_at": int(time.time()),
    }
    try:
        target = runtime_file(directory)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".backend-runtime-", suffix=".tmp", dir=str(target.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, target)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
        return target
    except Exception as exc:
        logger.warning("Port runtime file not written (%s): other processes use the preferred port.", exc)
        return None


def clear_runtime_file(directory: Path | str | None = None) -> None:
    """Delete the runtime file when it belongs to this process (another backend started meanwhile keeps its own)."""
    try:
        target = runtime_file(directory)
        info = _read_file(target)
        if info is not None and info.get("pid") not in (None, os.getpid()):
            return
        target.unlink(missing_ok=True)
    except Exception as exc:
        logger.debug("Port runtime file not deleted: %s", exc)


def _read_file(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    port, pid = data.get("port"), data.get("pid")
    if not isinstance(port, int) or isinstance(port, bool) or not 0 < port < 65536:
        return None
    if not isinstance(pid, int) or isinstance(pid, bool):
        return None
    return data


def read_runtime(directory: Path | str | None = None, *, require_live: bool = True) -> dict[str, Any] | None:
    """Content of the runtime file, or None when it is missing, unreadable or (by default) describes a process that no longer exists."""
    try:
        info = _read_file(runtime_file(directory))
    except Exception as exc:
        log_once.failure(logger, "network:runtime-file", "Port runtime file unreachable (%s): treated as absent", exc)
        return None
    log_once.recovered(logger, "network:runtime-file", "Port runtime file reachable again")
    if info is None:
        return None
    if require_live and not pid_alive(int(info["pid"])):
        return None
    return info


def read_runtime_port(directory: Path | str | None = None) -> int | None:
    info = read_runtime(directory)
    return int(info["port"]) if info else None


def current_port() -> int:
    """Port to reach the backend: the one of the runtime file of a live backend, otherwise the preferred port."""
    return read_runtime_port() or preferred_port()


def active_port() -> int:
    """Port this process listens on (published by `acquire_listen_port`), otherwise the preferred port (tests, `uvicorn app.main:app` started by hand)."""
    return _active_port if _active_port is not None else preferred_port()


def _terminate_after_cleanup(signum, _frame) -> None:
    release_port()
    signal.signal(signum, signal.SIG_DFL)
    signal.raise_signal(signum)


def _install_cleanup_hooks() -> None:
    global _cleanup_hooks_installed
    if _cleanup_hooks_installed:
        return
    _cleanup_hooks_installed = True
    atexit.register(release_port)
    if threading.current_thread() is threading.main_thread():
        install_termination_handler(_terminate_after_cleanup)


def acquire_listen_port() -> int:
    """Call once, before `uvicorn.run`: resolve the port, publish it (runtime file, `active_port()`) and report any fallback clearly."""
    global _active_port
    wanted = preferred_port()
    port = resolve_port(wanted)
    _active_port = port
    if port != wanted:
        logger.warning(
            "Port %d is busy: Bobine listens on the fallback port %d. Other devices must "
            "use http://<address>:%d. Windows: the firewall rule bound to the program covers this port. Linux: the "
            "rules installed by the packages cover ports %d to %d; outside this range, open it by hand.",
            wanted, port, port, DEFAULT_PORT, DEFAULT_PORT + FALLBACK_SPAN,
        )
    else:
        logger.info("Bobine listens on port %d.", port)
    write_runtime_file(port, wanted)
    _install_cleanup_hooks()
    return port


def release_port() -> None:
    """Call once uvicorn has stopped: delete the runtime file."""
    global _active_port
    _active_port = None
    clear_runtime_file()
