"""Lead given to the screens before a synchronized start: none while a single screen follows the channel."""
import logging
from typing import Callable

from app.utils import log_once

logger = logging.getLogger(__name__)


def lead_ms(display_counter: Callable[[str], int], channel: str, nominal_ms: float) -> float:
    key = f"lead:{channel}"
    try:
        screens = display_counter(channel)
    except Exception as exc:
        log_once.failure(logger, key, "Compte des écrans du canal %s illisible, départ sans avance : %s", channel, exc)
        return 0.0
    log_once.recovered(logger, key, "Compte des écrans du canal %s de nouveau lisible", channel)
    return nominal_ms if screens >= 2 else 0.0
