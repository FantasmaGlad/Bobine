import subprocess

from app.process.spawn import system_command

from .guard import guarded


def _brand_string() -> str:
    return subprocess.check_output(system_command("sysctl", "-n", "machdep.cpu.brand_string"), text=True, timeout=1).strip()


def cpu_name() -> str:
    return guarded(_brand_string)
