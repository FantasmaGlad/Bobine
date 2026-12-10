"""Application settings: every module registers its routes on the shared router of `core`."""
from . import backup, display, inputs, laptop_lid, maintenance, screen_sleep, values
from .core import router

__all__ = [
    "backup", "display", "inputs", "laptop_lid", "maintenance", "screen_sleep", "values",
    "router",
]
