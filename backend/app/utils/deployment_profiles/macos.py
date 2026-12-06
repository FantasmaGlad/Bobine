"""Handler du profil `macos` (app de bureau macOS, bundle `.app`)."""

import logging
import os
import shlex
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from app.desktop.system.macos import LAUNCH_AGENT_LABEL
from app.utils.deployment import ProfileHandler, UpdateUnsupported
from app.updates.orchestrator import download_with_progress, run_checked

logger = logging.getLogger(__name__)

_NOOP_REPORT: Callable[..., None] = lambda *a, **k: None

_APP_PATH = Path("/Applications/Bobine.app")

_RELAUNCH_SCRIPT = """#!/bin/sh
n=0
while kill -0 "$BOBINE_BACKEND_PID" 2>/dev/null && [ "$n" -lt 40 ]; do sleep 0.5; n=$((n+1)); done
kill -TERM "$BOBINE_TRAY_PID" 2>/dev/null
pkill -TERM -f "$BOBINE_BACKEND_BIN" 2>/dev/null
n=0
while { kill -0 "$BOBINE_TRAY_PID" 2>/dev/null || pgrep -f "$BOBINE_BACKEND_BIN" >/dev/null 2>&1; } && [ "$n" -lt 20 ]; do
    sleep 0.5; n=$((n+1))
done
kill -KILL "$BOBINE_TRAY_PID" 2>/dev/null
pkill -KILL -f "$BOBINE_BACKEND_BIN" 2>/dev/null
open "$BOBINE_APP"
rm -f "$0"
"""


def _is_bobine_tray(pid: int) -> bool:
    try:
        res = subprocess.run(
            ["ps", "-o", "comm=", "-p", str(pid)], capture_output=True, text=True, timeout=5, check=True
        )
    except Exception:
        return False
    return Path(res.stdout.strip()).name == "BobineTray"


def remove_installation(launch_agent: Path, app_path: Path) -> bool:
    """Retire l'agent de lancement puis le bundle ; s'arrête au premier échec, journalisé."""
    try:
        launch_agent.unlink(missing_ok=True)
        if app_path.exists():
            shutil.rmtree(app_path)
    except OSError as exc:
        logger.error("Désinstallation macOS incomplète : %s", exc)
        return False
    logger.info("Désinstallation macOS : agent de lancement et application retirés.")
    return True


class MacOSHandler(ProfileHandler):
    profile = "macos"

    def restart_services(self) -> None:
        logger.info("Arrêt du process pour redémarrage (relance attendue de BobineTray/LaunchAgent).")
        os._exit(0)

    def relaunch_application(self) -> None:
        """Redémarre tout le bundle (tray + backend) depuis les fichiers fraîchement installés."""
        tray_pid = os.getppid()
        if not _is_bobine_tray(tray_pid):
            logger.warning("Parent du backend différent de BobineTray : relance du seul backend.")
            self.restart_services()
            return
        try:
            script_path = Path(tempfile.gettempdir()) / "bobine_relaunch_runner.sh"
            script_path.write_text(_RELAUNCH_SCRIPT, encoding="utf-8")
            script_path.chmod(script_path.stat().st_mode | stat.S_IXUSR)
            subprocess.Popen(
                ["sh", str(script_path)],
                env={
                    **os.environ,
                    "BOBINE_APP": str(_APP_PATH),
                    "BOBINE_BACKEND_BIN": str(_APP_PATH / "Contents" / "MacOS" / "BobineBackend"),
                    "BOBINE_TRAY_PID": str(tray_pid),
                    "BOBINE_BACKEND_PID": str(os.getpid()),
                },
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True, close_fds=True,
            )
        except Exception:
            logger.exception("Script de relance macOS impossible à lancer : relance du seul backend.")
        self.restart_services()

    def can_self_uninstall(self) -> bool:
        return True

    def start_uninstall(self) -> None:
        remove_installation(Path.home() / "Library" / "LaunchAgents" / f"{LAUNCH_AGENT_LABEL}.plist", _APP_PATH)
        os._exit(0)

    def uninstall_instructions(self) -> str:
        return (
            "Quittez Bobine (icône de la barre de menus > Quitter), faites glisser "
            "Bobine.app depuis le dossier Applications vers la Corbeille, puis supprimez "
            "~/Library/LaunchAgents/com.bobine.app.plist pour désactiver le lancement automatique."
        )

    def supports_git_versioning(self) -> bool:
        return False

    def can_auto_apply(self) -> bool:
        return True

    def can_schedule_auto_apply(self) -> bool:
        return False

    def apply_update(
        self,
        target_tag: str | None = None,
        download_url: str | None = None,
        asset_digest: str | None = None,
        report: Callable[..., None] | None = None,
    ) -> None:
        report = report or _NOOP_REPORT
        if not download_url:
            raise UpdateUnsupported(
                "Aucun lien de téléchargement disponible pour mettre à jour l'application macOS (.dmg)."
            )

        dmg_path = Path(tempfile.gettempdir()) / "Bobine-update.dmg"
        report("downloading", percent=0, message="Téléchargement de l'image disque…")
        download_with_progress(
            download_url, dmg_path, asset_digest,
            on_progress=lambda pct: report("downloading", percent=pct, message=f"Téléchargement : {pct}%"),
            on_verifying=lambda: report("verifying", message="Vérification de l'intégrité de l'image disque…"),
        )

        report("installing", message="Montage de l'image disque…")
        try:
            _install_from_image(dmg_path, report)
        finally:
            try:
                dmg_path.unlink(missing_ok=True)
            except OSError as e:
                logger.debug(f"Suppression de l'image disque impossible : {e}")

        report("restarting", message="Redémarrage…")
        self.relaunch_application()


def _attach(dmg_path: Path) -> str:
    result = run_checked(["hdiutil", "attach", "-nobrowse", "-plist", str(dmg_path)], timeout=60)
    for line in result.stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("<string>/Volumes/"):
            return stripped.removeprefix("<string>").removesuffix("</string>")
    raise RuntimeError("Point de montage introuvable dans la sortie de hdiutil.")


def _detach(mount_point: str) -> None:
    try:
        run_checked(["hdiutil", "detach", mount_point, "-quiet"], timeout=30)
    except Exception as e:
        logger.warning(f"Échec du démontage de l'image disque ({mount_point}) : {e}")


def admin_command(command: list[str]) -> list[str]:
    """Commande lancée avec l'invite d'administrateur de macOS, comme pkexec sous Linux."""
    script = shlex.join(command).replace("\\", "\\\\").replace('"', '\\"')
    return ["osascript", "-e", f'do shell script "{script}" with prompt "Bobine installe sa mise à jour." with administrator privileges']


def _replace_application(source_app: Path) -> None:
    try:
        run_checked(admin_command(["rsync", "-a", "--delete", f"{source_app}/", f"{_APP_PATH}/"]), timeout=600)
    except RuntimeError as e:
        if "-128" in str(e):
            raise UpdateUnsupported("Mise à jour annulée : l'autorisation administrateur a été refusée.") from e
        raise


def _install_from_image(dmg_path: Path, report: Callable[..., None]) -> None:
    mount_point = _attach(dmg_path)
    try:
        source_app = Path(mount_point) / "Bobine.app"
        if not source_app.exists():
            raise RuntimeError(f"Bobine.app introuvable dans l'image montée ({mount_point}).")
        report("verifying", message="Vérification de la signature de l'application…")
        run_checked(["codesign", "--verify", "--deep", "--strict", str(source_app)], timeout=120)
        report("installing", message="Remplacement de l'application (autorisation administrateur demandée)…")
        _replace_application(source_app)
    finally:
        _detach(mount_point)
