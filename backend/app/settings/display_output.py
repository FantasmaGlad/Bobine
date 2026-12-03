"""Sortie affichée par canal (kiosque, cinéma, radio) : lecture et enregistrement."""

from sqlalchemy.orm import Session

from app.api.contract import CHANNELS, DISPLAY_OUTPUTS_BY_CHANNEL
from app.database.settings_store import get_setting, put_setting
from app.outputs import WIRED_OUTPUT, get_output
from app.utils.deployment import get_deployment_profile

from .display_mode import get_effective_wired_display_mode

DISPLAY_OUTPUT_KEYS = {channel: f"display_output_{channel}" for channel in CHANNELS}


def get_display_output_value(db: Session, channel: str = WIRED_OUTPUT.id) -> str:
    """Valeur de sortie active pour un canal, réutilisable hors endpoint (verrouillage cinéma dans api/routes/playback/)."""
    value = get_setting(db, DISPLAY_OUTPUT_KEYS[channel])
    if value in DISPLAY_OUTPUTS_BY_CHANNEL[channel]:
        return value
    if get_output(channel).wired:
        if get_deployment_profile() == "android" or get_effective_wired_display_mode(db) == "dual_screen":
            return "cinema"
    return "kiosk"


def persist_display_output(db: Session, channel: str, output: str) -> str:
    previous_output = get_display_output_value(db, channel)
    put_setting(db, DISPLAY_OUTPUT_KEYS[channel], output)
    db.commit()
    return previous_output
