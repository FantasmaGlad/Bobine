import logging
from typing import Any

from ..platforms import detected
from . import android, rules

logger = logging.getLogger(__name__)


def diagnose() -> dict[str, Any]:
    if "android" not in detected():
        return rules.unsupported()
    try:
        timeout, can_disable = android.read()
    except Exception as exc:
        logger.warning("Lecture du délai de mise en veille Android impossible : %s", exc)
        return rules.unsupported()
    return rules.report(timeout, can_disable)
