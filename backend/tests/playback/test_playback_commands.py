import os

os.environ.setdefault("BOBINE_DATABASE_URL", "sqlite:///data/test_database.db")

import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.api import contract
from app.api.routes.playback import commands, radio_commands
from app.main import app

GENERATOR = Path(__file__).resolve().parents[3] / "scripts" / "generators" / "sync_playback_commands.py"


def test_every_socket_command_is_a_command_of_the_api_or_a_player_report():
    assert set(commands._HANDLERS) - set(contract.PLAYBACK_ACTIONS) == set(contract.PLAYBACK_REPORTS)
    assert set(radio_commands._HANDLERS) - set(contract.RADIO_ACTIONS) == set(contract.RADIO_REPORTS)
    assert set(contract.PLAYBACK_ACTIONS) <= set(commands._HANDLERS) and set(contract.RADIO_ACTIONS) <= set(radio_commands._HANDLERS)


def test_player_reports_stay_off_the_command_api():
    client = TestClient(app)
    for report in contract.PLAYBACK_REPORTS:
        assert client.post(f"/api/outputs/cable/playback/{report}", json={}).status_code == 404, report
    for report in contract.RADIO_REPORTS:
        assert client.post(f"/api/outputs/cable/radio/{report}", json={}).status_code == 404, report


def test_the_interface_types_its_commands_from_the_contract():
    result = subprocess.run([sys.executable, str(GENERATOR), "--check"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
