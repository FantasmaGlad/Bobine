"""Display mode of the wired screen (extended, mirror, single): setting and effective value."""

from sqlalchemy.orm import Session

from app.host.deployment import (
    get_deployment_profile,
)
from app.outputs.display_state import (
    DEFAULT_DISPLAY_MODE_SETTING,
    VALID_DISPLAY_MODE_SETTINGS,
    effective_wired_display_mode,
    get_hardware_state,
)

from app.database.settings_store import get_setting


def get_display_mode_setting(db: Session) -> str:
    value = get_setting(db, "display_mode_setting") or DEFAULT_DISPLAY_MODE_SETTING
    return value if value in VALID_DISPLAY_MODE_SETTINGS else DEFAULT_DISPLAY_MODE_SETTING


def get_effective_wired_display_mode(db: Session) -> str:
    """Effective wired display mode: forced from the administration, otherwise derived from the external displays really connected."""
    default = "dual_screen" if get_deployment_profile() == "android" else "headless"
    return effective_wired_display_mode(
        get_display_mode_setting(db), get_hardware_state().external_count, default
    )
