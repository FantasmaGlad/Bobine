"""Emplacements de Bobine selon la plateforme : installation, données, configuration globale."""
from pathlib import Path

from .registry import data_root, global_config_path, install_root, internal_root

ROOT_DIR = install_root(Path(__file__).resolve().parents[2])

__all__ = ["ROOT_DIR", "data_root", "global_config_path", "install_root", "internal_root"]
