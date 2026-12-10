"""`bobine` command: control and diagnose Bobine without a browser, locally or on a machine of the network."""
from .client import Client, local_version
from .core import COMMANDS, EXIT_ERROR, EXIT_NOT_FOUND, EXIT_OK, EXIT_REFUSED, EXIT_UNREACHABLE, EXIT_USAGE, CliError
from .entry import main
from .parser import build_parser

__all__ = [
    "COMMANDS", "EXIT_ERROR", "EXIT_NOT_FOUND", "EXIT_OK", "EXIT_REFUSED", "EXIT_UNREACHABLE", "EXIT_USAGE",
    "CliError", "Client", "build_parser", "local_version", "main",
]
