"""Handler of the `windows` profile (desktop application, PyInstaller .exe and Inno Setup installer)."""

import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

from app.process.spawn.windows import system_directories
from app.host.deployment import ProfileHandler, UpdateUnsupported
from app.updates.orchestrator import download_with_progress, status_file_path

logger = logging.getLogger(__name__)

_NOOP_REPORT: Callable[..., None] = lambda *a, **k: None


def _detached_creationflags() -> int:
    flags = 0
    if hasattr(subprocess, "DETACHED_PROCESS"):
        flags |= subprocess.DETACHED_PROCESS
    if hasattr(subprocess, "CREATE_NEW_PROCESS_GROUP"):
        flags |= subprocess.CREATE_NEW_PROCESS_GROUP
    return flags


def uninstall_command(batch: Path) -> list[str]:
    system32, _ = system_directories()
    return [str(Path(system32) / "cmd.exe"), "/c", str(batch)]


def update_command(script: Path) -> list[str]:
    _, powershell = system_directories()
    return [
        str(Path(powershell) / "powershell.exe"),
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(script),
    ]


def write_runner(suffix: str, content: str, encoding: str) -> Path:
    handle, name = tempfile.mkstemp(prefix="bobine-runner-", suffix=suffix)
    with os.fdopen(handle, "w", encoding=encoding) as runner:
        runner.write(content)
    return Path(name)


def _reserve_installer() -> Path:
    handle, name = tempfile.mkstemp(prefix="Bobine-Setup-", suffix=".exe")
    os.close(handle)
    return Path(name)


def _app_dir() -> Path:
    return (
        Path(sys.executable).parent
        if getattr(sys, "frozen", False)
        else Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Bobine"
    )


_RUNNER_TEMPLATE = """
Start-Sleep -Seconds 2
$installer = "{installer}"
$tray = "{tray}"
$statusFile = "{status}"

function Write-Status($step, $message, $error) {{
    $result = [ordered]@{{
        step = $step
        percent = $(if ($step -eq "done") {{ 100 }} else {{ $null }})
        message = $message
        error = $error
        updated_at = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    }}
    $result | ConvertTo-Json | Set-Content -Path $statusFile -Encoding utf8
}}

$proc = Start-Process -FilePath $installer -ArgumentList "/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART","/CLOSEAPPLICATIONS" -Wait -PassThru
$exitCode = $proc.ExitCode
Remove-Item -Path $installer -ErrorAction SilentlyContinue

if ($exitCode -ne 0) {{
    Write-Status "failed" "Installation Windows echouee (code $exitCode)." "install_exit_code_$exitCode"
    Remove-Item -Path $MyInvocation.MyCommand.Path -ErrorAction SilentlyContinue
    exit $exitCode
}}

$launched = $false
for ($i = 0; $i -lt 5; $i++) {{
    if (Test-Path $tray) {{
        Start-Process -FilePath $tray
        $launched = $true
        break
    }}
    Start-Sleep -Seconds 3
}}

if ($launched) {{
    Write-Status "done" "Mise a jour installee et application relancee avec succes." $null
}} else {{
    Write-Status "failed" "Installation reussie mais BobineTray.exe introuvable pour la relance automatique." "tray_not_found"
}}
Remove-Item -Path $MyInvocation.MyCommand.Path -ErrorAction SilentlyContinue
"""


class WindowsHandler(ProfileHandler):
    profile = "windows"

    def restart_services(self) -> None:
        logger.info("Arrêt du process pour redémarrage (relance attendue de BobineTray).")
        os._exit(0)

    def can_self_uninstall(self) -> bool:
        return True

    def start_uninstall(self) -> None:
        app_dir = _app_dir()
        uninstaller = app_dir / "unins000.exe"
        batch_content = f"""@echo off
timeout /t 2 /nobreak > NUL
if exist "{uninstaller}" (
    start "" "{uninstaller}"
)
del "%~f0" > NUL 2>&1
"""
        subprocess.Popen(
            uninstall_command(write_runner(".bat", batch_content, "latin1")),
            creationflags=_detached_creationflags(), close_fds=True,
        )
        self.restart_services()

    def uninstall_instructions(self) -> str:
        return (
            "Ouvrez « Applications et fonctionnalités » dans les paramètres "
            "Windows (ou exécutez le désinstalleur dans le dossier "
            "d'installation de Bobine) pour retirer l'application."
        )

    def supports_git_versioning(self) -> bool:
        return False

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
        if not download_url:
            raise UpdateUnsupported(
                "Aucun lien de téléchargement disponible pour mettre à jour l'application Windows (.exe)."
            )

        installer_path = _reserve_installer()
        report("downloading", percent=0, message="Téléchargement de l'installeur…")
        logger.info(f"Téléchargement de l'installeur Windows depuis {download_url}...")
        try:
            download_with_progress(
                download_url, installer_path, asset_digest,
                on_progress=lambda pct: report("downloading", percent=pct, message=f"Téléchargement : {pct}%"),
                on_verifying=lambda: report("verifying", message="Vérification de l'intégrité de l'installeur…"),
            )
        except BaseException:
            installer_path.unlink(missing_ok=True)
            raise

        tray_exe = _app_dir() / "BobineTray.exe"
        status_path = status_file_path()
        status_path.parent.mkdir(parents=True, exist_ok=True)
        ps_script = _RUNNER_TEMPLATE.format(installer=installer_path, tray=tray_exe, status=status_path)
        ps_script_path = write_runner(".ps1", ps_script, "utf-8")

        report("installing", message="Installation en cours (l'application va redémarrer)…")
        logger.info(f"Lancement du runner PowerShell de mise à jour {ps_script_path}...")
        subprocess.Popen(update_command(ps_script_path), creationflags=_detached_creationflags(), close_fds=True)

        report("restarting", message="Redémarrage…")
        self.restart_services()
