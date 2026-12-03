"""Réglages de l'application : chaque module inscrit ses routes sur le routeur commun de `core`."""
from . import access, backup, display, inputs, laptop_lid, maintenance, values
from .core import router, stored_language

__all__ = [
    "access", "backup", "display", "inputs", "laptop_lid", "maintenance", "values",
    "router", "stored_language",
]
