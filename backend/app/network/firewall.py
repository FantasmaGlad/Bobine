"""Le pare-feu du système laisse-t-il le réseau local joindre Bobine ?"""
from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path

from app import host
from app.network.local_networks import FIREWALL_NETWORKS
from app.process.spawn import system_command

logger = logging.getLogger(__name__)

SOCKETFILTERFW = "/usr/libexec/ApplicationFirewall/socketfilterfw"
LOCAL_NETWORKS = ",".join(FIREWALL_NETWORKS)


def _run(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(system_command(*command), capture_output=True, text=True, timeout=5)


def _windows_rule_is_usable(output: str, executable: str) -> bool:
    fields = {key.strip().lower(): value.strip() for key, _, value in (line.partition(":") for line in output.splitlines())}
    enabled = fields.get("enabled") or fields.get("activé")
    program = fields.get("program") or fields.get("programme")
    remote = fields.get("remoteip") or fields.get("adresse ip distante")
    if enabled and enabled.lower() in {"no", "non"}:
        return False
    if program and program.lower() not in {"any", "tout"} and program.lower() != executable.lower():
        return False
    return not (remote and remote.lower() in {"any", "tout"})


def _socketfilterfw(*arguments: str) -> str | None:
    result = _run([SOCKETFILTERFW, *arguments])
    if result.returncode != 0 and not result.stdout.strip():
        logger.warning("socketfilterfw %s : code %s, %s", arguments[0], result.returncode, result.stderr.strip())
        return None
    return result.stdout


def _macos_status(executable: str) -> dict:
    if not Path(SOCKETFILTERFW).exists():
        return {"state": "not_checked", "reason": "socketfilterfw absent"}
    unreadable = {"state": "not_checked", "reason": "socketfilterfw en échec"}
    global_state = _socketfilterfw("--getglobalstate")
    if global_state is None:
        return unreadable
    if "State = 0" in global_state:
        return {"state": "allowed", "reason": "pare-feu macOS désactivé"}
    block_all_state, app_state = _socketfilterfw("--getblockall"), _socketfilterfw("--getappblocked", executable)
    if block_all_state is None or app_state is None:
        return unreadable
    block_all = "enabled" in block_all_state.lower()
    app = app_state.lower()
    if block_all or "blocked" in app or "not part of the firewall" in app:
        remedy = (f'sudo {SOCKETFILTERFW} --add "{executable}" && sudo {SOCKETFILTERFW} --unblockapp "{executable}"'
                  + (f" && sudo {SOCKETFILTERFW} --setblockall off" if block_all else ""))
        return {"state": "blocked", "remedy": remedy}
    return {"state": "allowed"}


def _windows_status(executable: str) -> dict:
    rule = _run(["netsh", "advfirewall", "firewall", "show", "rule", "name=Bobine", "verbose"])
    if rule.returncode == 0 and _windows_rule_is_usable(rule.stdout, executable):
        return {"state": "allowed"}
    remedy = ('netsh advfirewall firewall add rule name="Bobine" dir=in action=allow '
              f'program="{executable}" enable=yes profile=any remoteip={LOCAL_NETWORKS} '
              "(invite de commandes en administrateur), ou réinstaller Bobine")
    return {"state": "rule_missing", "remedy": remedy}


_CHECKS = {"darwin": _macos_status, "win32": _windows_status}


def status(platform: str | None = None, executable: str | None = None) -> dict:
    """`state` : `allowed`, `blocked`, `rule_missing` ou `not_checked` ; `remedy` quand il faut agir."""
    platform = platform or host.platform_id()
    executable = executable or sys.executable
    frozen = getattr(sys, "frozen", False) or executable.endswith(("BobineBackend", "BobineBackend.exe"))
    if not frozen:
        return {"state": "not_checked", "reason": "installation de développement"}
    check = _CHECKS.get(platform)
    if check is None:
        return {"state": "not_checked", "reason": "état lisible seulement en administrateur sur ce système"}
    return check(executable)
