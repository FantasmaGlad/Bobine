from app.process.spawn import system_command

from .command import first_line


def storage_model() -> str:
    return first_line(system_command("powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_DiskDrive).Model"), 2, str.strip)
