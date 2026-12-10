"""Laptop lid: presence and running with the lid closed."""
from .registry import has_lid, prevent_sleep, set_prevent_sleep

__all__ = ["has_lid", "prevent_sleep", "set_prevent_sleep"]
