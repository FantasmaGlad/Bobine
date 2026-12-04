"""Réglages de l'application : chaque module inscrit ses routes sur le routeur commun de `core`."""
from . import backup, display, inputs, laptop_lid, maintenance, screen_sleep, values
from .core import router

__all__ = [
    "backup", "display", "inputs", "laptop_lid", "maintenance", "screen_sleep", "values",
    "router",
]
