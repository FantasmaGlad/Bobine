"""Délai système qui éteint l'écran malgré le maintien allumé de Bobine."""

from app.api.responses import ScreenSleep
from app.hardware import screen_sleep

from .core import router


@router.get("/screen-sleep", response_model=ScreenSleep)
def get_screen_sleep():
    """Indique si le système éteindra l'écran après un délai sans action à la télécommande."""
    return screen_sleep.diagnose()
