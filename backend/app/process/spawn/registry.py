import logging
import os
import shutil
import sys
from pathlib import Path

from . import linux, posix, windows

logger = logging.getLogger(__name__)

_resolved: dict[str, str] = {}


def _platform():
    if os.name == "nt":
        return windows
    return linux if sys.platform.startswith("linux") else posix


def executable_name(name: str) -> str:
    """Nom du fichier exécutable d'un programme sur cette plateforme."""
    return f"{name}{_platform().SUFFIX}"


def hidden_console_kwargs() -> dict:
    """Arguments de `Popen` qui empêchent l'ouverture d'une console (Windows)."""
    return _platform().hidden_console_kwargs()


def tied_to_parent_kwargs() -> dict:
    """Arguments de `Popen` d'un démon qui doit s'arrêter avec Bobine (signal de mort du parent sous Linux)."""
    return _platform().tied_to_parent_kwargs()


def restrict_directory(path) -> None:
    """Réserve un dossier au seul utilisateur courant (POSIX)."""
    _platform().restrict_directory(path)


def system_binary(name: str) -> str | None:
    """Chemin d'un binaire du système : dossiers connus de la plateforme, sinon le PATH, journalisé une fois."""
    if name in _resolved:
        return _resolved[name]
    filename = executable_name(name)
    found = next(
        (str(Path(directory) / filename) for directory in _platform().system_directories()
         if (Path(directory) / filename).is_file()),
        None,
    )
    if found is None:
        found = shutil.which(name)
        if found is not None:
            logger.info("%s missing from the system directories, taken from the PATH: %s", name, found)
    if found is not None:
        _resolved[name] = found
    return found


def system_command(name: str, *arguments: str) -> list[str]:
    """Ligne de commande d'un binaire du système par son chemin ; `FileNotFoundError` s'il est absent."""
    path = system_binary(name)
    if path is None:
        raise FileNotFoundError(name)
    return [path, *arguments]
