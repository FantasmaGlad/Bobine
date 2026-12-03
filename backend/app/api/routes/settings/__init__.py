"""Réglages de l'application : chaque module inscrit ses routes sur le routeur commun de `core`."""
from . import backup, display, inputs, laptop_lid, maintenance, values
from .core import router

__all__ = [
    "backup", "display", "inputs", "laptop_lid", "maintenance", "values",
    "router",
]
