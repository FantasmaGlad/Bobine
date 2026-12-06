from pathlib import Path

LAUNCH_AGENT_LABEL = "com.bobine.app"


def launch_agent_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LAUNCH_AGENT_LABEL}.plist"
