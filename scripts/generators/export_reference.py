#!/usr/bin/env python3
"""Écrit la référence de la commande bobine et de l'API (docs/reference/), ou vérifie qu'elle est à jour (--check)."""

from __future__ import annotations

import json
import logging
import sys
import warnings

from generated_files import REPO_DIR, run

TARGET = REPO_DIR / "docs" / "reference"


def _render(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def outputs() -> dict:
    sys.path.insert(0, str(REPO_DIR / "backend"))
    warnings.filterwarnings("ignore")
    logging.disable(logging.CRITICAL)
    from app.cli import build_parser
    from app.main import app
    from app.reference.api import api_reference
    from app.reference.cli import cli_reference

    return {TARGET / "cli.json": _render(cli_reference(build_parser())), TARGET / "api.json": _render(api_reference(app.openapi()))}


if __name__ == "__main__":
    raise SystemExit(run(__doc__, "export_reference.py", outputs))
