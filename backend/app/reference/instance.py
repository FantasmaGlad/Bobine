from __future__ import annotations

from functools import cache
from typing import Any

from fastapi import FastAPI

from app.reference.api import api_reference
from app.reference.cli import cli_reference
from app.utils.version import get_app_version


@cache
def instance_reference(app: FastAPI) -> dict[str, Any]:
    from app.cli import build_parser

    return {"version": get_app_version(), "api": api_reference(app.openapi()), "cli": cli_reference(build_parser())}
