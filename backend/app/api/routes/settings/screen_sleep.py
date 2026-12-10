"""System delay that turns the screen off although Bobine keeps it on."""

from app.api.responses import ScreenSleep
from app.hardware import screen_sleep

from .core import router


@router.get("/screen-sleep", response_model=ScreenSleep)
def get_screen_sleep():
    """Tell whether the system turns the screen off after a delay without remote action."""
    return screen_sleep.diagnose()
