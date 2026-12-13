"""State machine of the system update."""

import asyncio
import hashlib
import json
import logging
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from app.api.errors import redact_paths
from app.updates.bounded_read import ResponseTooLarge
from app.updates.signature.release import signed_asset_digest
from app.host.deployment import UpdateUnsupported, get_profile_handler
from app.host.version import get_build_fingerprint
from app.events.ws_manager import manager as ws_manager

logger = logging.getLogger(__name__)

DOWNLOAD_CHUNK_SIZE = 64 * 1024
DOWNLOAD_TIMEOUT_SECONDS = 30
DOWNLOAD_ATTEMPTS = 3

_lock = asyncio.Lock()

_state: dict[str, Any] = {
    "step": "idle",
    "percent": None,
    "message": None,
    "target_version": None,
    "triggered_by": None,
    "started_at": None,
    "updated_at": None,
    "error": None,
    "acknowledged_started_at": None,
    "from_fingerprint": None,
}

_INTERNAL_KEYS = ("from_fingerprint",)


def _public_state() -> dict[str, Any]:
    return {k: v for k, v in _state.items() if k not in _INTERNAL_KEYS}


def is_running() -> bool:
    """Used by `POST /api/updates/apply` to answer 409 instead of starting a second concurrent pipeline."""
    return _lock.locked()


def get_status() -> dict[str, Any]:
    """Current state (or last known): defensive copy, never the internal object the pipeline mutates."""
    return _public_state()


def status_file_path() -> Path:
    """Public path, also used by the handlers whose installer runs in a detached script that outlives this process."""
    from app.config import settings as runtime_settings
    return Path(runtime_settings.logs_dir) / "update_status.json"


def _status_file_path() -> Path:
    return status_file_path()


def _persist_state() -> None:
    try:
        path = _status_file_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(_state), encoding="utf-8")
    except Exception as e:
        logger.debug(f"Persisting the update state failed: {e}")


def load_persisted_state_at_startup() -> None:
    """Reload the last known state at process startup."""
    try:
        path = _status_file_path()
        if not path.exists():
            return
        persisted = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(persisted, dict):
            return
        _state.update(persisted)
        if _state.get("step") in ("done", "failed", "idle"):
            return
        previous = _state.get("from_fingerprint")
        applied = bool(previous) and previous != get_build_fingerprint()
        if applied:
            _state.update(
                step="done", percent=100, error=None,
                message="Mise à jour terminée avec succès.",
            )
        elif _state.get("step") == "awaiting_user_confirmation":
            _state.update(step="idle", percent=None, message=None, error=None)
        else:
            _state.update(
                step="failed",
                error="Le service s'est arrêté avant la fin de la mise à jour — "
                      "la version installée n'a pas changé.",
            )
            _state["message"] = _state["error"]
        _persist_state()
    except Exception as e:
        logger.debug(f"Reading back the persisted update state failed: {e}")


async def report_external_event(
    step: str,
    message: str | None = None,
    error: str | None = None,
    percent: int | None = None,
) -> None:
    """Public entry point for an event that does not come from `run_update_pipeline` itself; today only the Android callback."""
    await _set_state(step=step, message=message, error=error, percent=percent)


async def acknowledge_current() -> dict[str, Any]:
    """Mark the current update cycle (`started_at`) as seen by the user; called by `POST /api/updates/acknowledge` when the notification or the banner is closed by hand."""
    _state["acknowledged_started_at"] = _state.get("started_at")
    try:
        await ws_manager.broadcast({"event": "update_progress", **_public_state()})
    except Exception as e:
        logger.warning(f"Broadcasting the update acknowledgement failed: {e}")
    _persist_state()
    return _public_state()


async def _set_state(**kwargs: Any) -> None:
    _state.update(kwargs)
    _state["updated_at"] = time.time()
    try:
        await ws_manager.broadcast({"event": "update_progress", **_public_state()})
    except Exception as e:
        logger.warning(f"Broadcasting the update progress failed: {e}")
    _persist_state()


def make_reporter(loop: asyncio.AbstractEventLoop) -> Callable[..., None]:
    """Synchronous callback passed to the profile handlers."""

    def report(step: str, percent: int | None = None, message: str | None = None) -> None:
        asyncio.run_coroutine_threadsafe(
            _set_state(step=step, percent=percent, message=message), loop
        )

    return report


def clean_subprocess_env() -> dict[str, str]:
    """Sanitized environment for any subprocess that runs an external system binary (systemctl, dpkg, git) from this process."""
    env = dict(os.environ)
    for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH", "LIBPATH"):
        original = env.pop(f"{name}_ORIG", None)
        if original:
            env[name] = original
        else:
            env.pop(name, None)
    return env


def run_checked(
    cmd: list[str],
    cwd: Path | str | None = None,
    timeout: float = 45.0,
) -> subprocess.CompletedProcess:
    """`subprocess.run` that fails loudly (exception with stdout and stderr included) instead of letting the caller forget to check `returncode`."""
    result = subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout,
        env=clean_subprocess_env(),
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Commande échouée ({' '.join(cmd)}, code {result.returncode}) : "
            f"{(result.stderr or result.stdout).strip()[:500]}"
        )
    return result


def download_with_progress(
    url: str,
    dest: Path,
    expected_digest: str | None,
    on_progress: Callable[[int], None] | None = None,
    on_verifying: Callable[[], None] | None = None,
) -> None:
    """Chunked download, with a timeout and an integrity check."""
    if not expected_digest:
        raise RuntimeError(
            "Empreinte d'intégrité indisponible pour cet asset — "
            "installation annulée par précaution."
        )
    part = dest.with_name(dest.name + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, DOWNLOAD_ATTEMPTS + 1):
        try:
            hasher = _download_once(url, part, on_progress)
            break
        except ResponseTooLarge:
            part.unlink(missing_ok=True)
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last_error = e
            part.unlink(missing_ok=True)
            if isinstance(e, OSError) and getattr(e, "errno", None) == 28:
                raise RuntimeError("Espace disque insuffisant pour télécharger la mise à jour.") from e
            logger.warning(f"Download interrupted (attempt {attempt}/{DOWNLOAD_ATTEMPTS}): {e}")
            if attempt < DOWNLOAD_ATTEMPTS:
                time.sleep(2 * attempt)
    else:
        raise RuntimeError(
            f"Téléchargement impossible après {DOWNLOAD_ATTEMPTS} tentatives : {last_error}"
        )

    if on_verifying:
        on_verifying()
    actual = hasher.hexdigest().lower()
    expected = expected_digest.split(":")[-1].lower()
    if actual != expected:
        part.unlink(missing_ok=True)
        raise RuntimeError(
            f"Empreinte SHA-256 invalide pour le fichier téléchargé "
            f"(attendu {expected[:12]}…, obtenu {actual[:12]}…) — "
            f"fichier supprimé, installation annulée par précaution."
        )
    part.replace(dest)
    if on_progress:
        on_progress(100)


def _download_once(url: str, part: Path, on_progress: Callable[[int], None] | None):
    req = urllib.request.Request(
        url, headers={"User-Agent": "Bobine-Updater/2.0 (+https://bobine.fit)"}
    )
    hasher = hashlib.sha256()
    last_percent = -1
    with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT_SECONDS) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        free = shutil.disk_usage(part.parent).free
        if total:
            if free < total * 1.2:
                raise RuntimeError(
                    f"Espace disque insuffisant pour la mise à jour "
                    f"({free // 1_048_576} Mo libres, {total // 1_048_576} Mo requis)."
                )
        read = 0
        with open(part, "wb") as f:
            while True:
                chunk = resp.read(DOWNLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                read += len(chunk)
                if not total and read * 1.2 > free:
                    raise ResponseTooLarge("Téléchargement interrompu : le fichier reçu dépasse l'espace disque disponible.")
                f.write(chunk)
                hasher.update(chunk)
                if total and on_progress:
                    percent = min(99, int(read * 100 / total))
                    if percent != last_percent:
                        last_percent = percent
                        on_progress(percent)
        if total and read != total:
            raise ConnectionError(f"Fichier tronqué ({read}/{total} octets reçus).")
    return hasher


async def run_update_pipeline(
    target_tag: str | None,
    download_url: str | None = None,
    asset_digest: str | None = None,
    triggered_by: str = "manual",
) -> None:
    """Apply the update and restart the services, through the handler of the current profile."""
    if _lock.locked():
        logger.warning("An update is already in progress: new request ignored.")
        return

    async with _lock:
        await _set_state(
            step="checking",
            percent=None,
            message="Préparation de la mise à jour…",
            target_version=target_tag,
            triggered_by=triggered_by,
            started_at=time.time(),
            error=None,
            acknowledged_started_at=None,
            from_fingerprint=get_build_fingerprint(),
        )
        logger.info(
            f"Starting the system update "
            f"(target: {target_tag or 'current branch'}, trigger: {triggered_by})..."
        )

        await asyncio.sleep(0.5)

        loop = asyncio.get_running_loop()
        report = make_reporter(loop)
        handler = get_profile_handler()
        try:
            if download_url and handler.release_signature_required:
                asset_digest = await asyncio.to_thread(signed_asset_digest, download_url, asset_digest)
            await asyncio.to_thread(
                handler.apply_update,
                target_tag=target_tag,
                download_url=download_url,
                asset_digest=asset_digest,
                report=report,
            )
            if not handler.async_completion:
                await _set_state(step="done", percent=100, message="Mise à jour terminée avec succès.")
        except UpdateUnsupported as e:
            logger.warning(f"Update not applicable on this profile: {e.message}")
            await _set_state(step="failed", message=e.message, error=e.message)
        except Exception as e:
            logger.error(f"Error applying the update: {e}")
            await _set_state(step="failed", message=redact_paths(str(e)), error=redact_paths(str(e)))
