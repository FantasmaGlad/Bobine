"""Handler of the `linux-desktop` profile (Linux desktop application: .deb, .rpm or .pkg.tar.zst)."""

import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Callable

from app.host.deployment import ProfileHandler, UpdateUnsupported
from app.updates.orchestrator import clean_subprocess_env, download_with_progress, run_checked

logger = logging.getLogger(__name__)

_NOOP_REPORT: Callable[..., None] = lambda *a, **k: None


def detect_linux_package_format() -> str:
    """Detect the Linux package format that installed Bobine (or the native one of the host distribution): `.deb`, `.rpm` or `.pkg.tar.zst`."""
    env_override = os.environ.get("BOBINE_LINUX_PKG_FORMAT", "").strip().lower()
    if env_override in (".deb", "deb"):
        return ".deb"
    if env_override in (".rpm", "rpm"):
        return ".rpm"
    if env_override in (".pkg.tar.zst", "arch", "pacman"):
        return ".pkg.tar.zst"

    env = clean_subprocess_env()
    for probe_cmd, ext in (
        (["dpkg", "-s", "bobine"], ".deb"),
        (["rpm", "-q", "bobine"], ".rpm"),
        (["pacman", "-Qi", "bobine"], ".pkg.tar.zst"),
    ):
        if shutil.which(probe_cmd[0]):
            try:
                res = subprocess.run(
                    probe_cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                    env=env,
                )
                if res.returncode == 0:
                    return ext
            except Exception as exc:
                logger.debug("detect_linux_package_format : %s", exc)

    if Path("/etc/arch-release").exists():
        return ".pkg.tar.zst"
    if Path("/etc/fedora-release").exists() or Path("/etc/redhat-release").exists():
        return ".rpm"
    if Path("/etc/debian_version").exists():
        return ".deb"

    if shutil.which("pacman") and not shutil.which("dpkg"):
        return ".pkg.tar.zst"
    if (shutil.which("dnf") or shutil.which("rpm")) and not shutil.which("dpkg"):
        return ".rpm"
    return ".deb"


SELF_UPDATE_SENTINEL = "/run/bobine-self-update-in-progress"
_SENTINEL_SCRIPT = f'touch {SELF_UPDATE_SENTINEL}; trap "rm -f {SELF_UPDATE_SENTINEL}" EXIT; "$@"'


def _as_root(command: list[str]) -> list[str]:
    return ["pkexec", "sh", "-c", _SENTINEL_SCRIPT, "sh", *command]


RESTART_COMMAND = ["systemctl", "--user", "--no-block", "restart", "bobine.service"]
REPLY_DELAY_SECONDS = 1.0
RESTART_TIMEOUT_SECONDS = 3
UNINSTALL_TIMEOUT_SECONDS = 300


def _run_logged(command: list[str], timeout: float) -> bool:
    """Run a system command without a shell; true when it succeeds, the failure is logged."""
    try:
        result = subprocess.run(
            command, env=clean_subprocess_env(), capture_output=True, text=True, timeout=timeout, start_new_session=True,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.warning("Commande %s impossible : %s", command[:3], exc)
        return False
    if result.returncode != 0:
        logger.warning("Commande %s en échec (code %s) : %s", command[:3], result.returncode, result.stderr.strip()[-300:])
    return result.returncode == 0


def _restart_then_exit() -> None:
    time.sleep(REPLY_DELAY_SECONDS)
    _run_logged(RESTART_COMMAND, RESTART_TIMEOUT_SECONDS)
    os._exit(0)


def uninstall_commands(pkg_fmt: str) -> list[list[str]]:
    """Package removal commands, from the most complete to the simplest."""
    if pkg_fmt == ".pkg.tar.zst":
        return [["pkexec", "pacman", "-Rns", "--noconfirm", "bobine"], ["pkexec", "pacman", "-R", "--noconfirm", "bobine"]]
    if pkg_fmt == ".rpm":
        return [["pkexec", "dnf", "remove", "-y", "bobine"], ["pkexec", "rpm", "-e", "bobine"]]
    return [["pkexec", "apt-get", "remove", "-y", "bobine"], ["pkexec", "dpkg", "-P", "bobine"], ["pkexec", "dpkg", "-r", "bobine"]]


def _uninstall_after_reply(commands: list[list[str]]) -> None:
    time.sleep(REPLY_DELAY_SECONDS)
    for command in commands:
        if _run_logged(command, UNINSTALL_TIMEOUT_SECONDS):
            return
    logger.error("Désinstallation Linux desktop : aucune commande de retrait n'a réussi.")


class LinuxDesktopHandler(ProfileHandler):
    profile = "linux-desktop"

    def _backend_dir(self) -> Path:
        return Path(__file__).resolve().parent.parent.parent.parent

    def _repo_root(self) -> Path:
        return self._backend_dir().parent

    def _is_git_clone(self) -> bool:
        return (self._repo_root() / ".git").exists()

    def restart_services(self) -> None:
        logger.info("Déclenchement du redémarrage du service bureau Linux (BobineTray ou systemd --user)...")
        threading.Thread(target=_restart_then_exit, daemon=True).start()

    def can_self_uninstall(self) -> bool:
        return not self._is_git_clone()

    def start_uninstall(self) -> None:
        commands = uninstall_commands(detect_linux_package_format())
        threading.Thread(target=_uninstall_after_reply, args=(commands,), daemon=True).start()
        logger.info("Désinstallation Linux desktop déclenchée en tâche de fond via pkexec.")

    def uninstall_instructions(self) -> str:
        if self._is_git_clone():
            return "Installation depuis les sources : arrêtez Bobine puis supprimez le dossier du dépôt."
        pkg_fmt = detect_linux_package_format()
        if pkg_fmt == ".pkg.tar.zst":
            return (
                "Pour désinstaller Bobine manuellement, exécutez dans un terminal : "
                "sudo pacman -Rns bobine."
            )
        if pkg_fmt == ".rpm":
            return (
                "Pour désinstaller Bobine manuellement, exécutez dans un terminal : "
                "sudo dnf remove bobine (ou utilisez votre logithèque habituelle)."
            )
        return (
            "Pour désinstaller Bobine manuellement, exécutez dans un terminal : "
            "sudo apt remove bobine (ou utilisez votre logithèque habituelle)."
        )

    def supports_git_versioning(self) -> bool:
        return self._is_git_clone()

    def can_auto_apply(self) -> bool:
        return True

    def can_schedule_auto_apply(self) -> bool:
        return True

    def apply_update(
        self,
        target_tag: str | None = None,
        download_url: str | None = None,
        asset_digest: str | None = None,
        report: Callable[..., None] | None = None,
    ) -> None:
        report = report or _NOOP_REPORT
        if self._is_git_clone():
            report("checking", message="Récupération de la nouvelle version…")
            _git_update(self._backend_dir().parent, target_tag)
            report("restarting", message="Redémarrage…")
            self.restart_services()
            return
        if not download_url:
            raise UpdateUnsupported(
                "Aucun lien de téléchargement disponible pour mettre à jour le paquet Linux."
            )
        pkg_ext = _package_extension(download_url)
        pkg_file = Path(tempfile.mkdtemp(prefix="bobine-update-")) / f"bobine_update{pkg_ext}"
        report("downloading", percent=0, message=f"Téléchargement du paquet {pkg_ext}…")
        download_with_progress(
            download_url, pkg_file, asset_digest,
            on_progress=lambda pct: report("downloading", percent=pct, message=f"Téléchargement : {pct}%"),
            on_verifying=lambda: report("verifying", message="Vérification de l'intégrité du paquet…"),
        )
        report("installing", message="Installation du paquet (autorisation système requise)…")
        _install_package(pkg_ext, pkg_file)
        report("restarting", message="Redémarrage de Bobine…")
        self.restart_services()


def _git_update(repo_dir: Path, target_tag: str | None) -> None:
    if target_tag:
        run_checked(["git", "fetch", "--tags", "--force"], cwd=repo_dir, timeout=45)
        run_checked(["git", "checkout", target_tag], cwd=repo_dir, timeout=45)
        logger.info(f"git checkout {target_tag} (dev linux) effectué avec succès.")
    else:
        run_checked(["git", "pull", "--ff-only"], cwd=repo_dir, timeout=45)
        logger.info("git pull --ff-only (dev linux) effectué avec succès.")


def _package_extension(download_url: str) -> str:
    path = download_url.lower().split("?", 1)[0]
    for ext in (".pkg.tar.zst", ".rpm", ".deb"):
        if path.endswith(ext):
            return ext
    return detect_linux_package_format()


def _install_command(pkg_ext: str, pkg_file: Path) -> tuple[list[str], int]:
    if pkg_ext == ".pkg.tar.zst":
        return ["pacman", "-U", "--noconfirm", str(pkg_file)], 180
    if pkg_ext == ".rpm":
        if shutil.which("dnf"):
            return ["dnf", "install", "-y", str(pkg_file)], 180
        return ["rpm", "-Uvh", "--replacepkgs", str(pkg_file)], 180
    if shutil.which("apt-get"):
        return ["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", "--allow-downgrades", str(pkg_file)], 900
    return ["dpkg", "-i", str(pkg_file)], 180


def _install_package(pkg_ext: str, pkg_file: Path) -> None:
    command, timeout = _install_command(pkg_ext, pkg_file)
    try:
        run_checked(_as_root(command), timeout=timeout)
    except Exception as e:
        raise RuntimeError(f"Échec de l'installation du paquet {pkg_ext} : {e}") from e
    finally:
        try:
            pkg_file.unlink(missing_ok=True)
            pkg_file.parent.rmdir()
        except OSError as e:
            logger.debug(f"Nettoyage du paquet téléchargé impossible : {e}")
