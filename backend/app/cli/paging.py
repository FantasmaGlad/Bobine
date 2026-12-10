from __future__ import annotations

import argparse

from .specs.fields import field_help

def _positive(raw: str) -> int:
    value = int(raw)
    if value < 1:
        raise argparse.ArgumentTypeError("positive integer expected")
    return value


def _natural(raw: str) -> int:
    value = int(raw)
    if value < 0:
        raise argparse.ArgumentTypeError("positive integer or zero expected")
    return value


def paged(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    parser.add_argument("--limit", type=_positive, help=field_help("limit"))
    parser.add_argument("--offset", type=_natural, help=field_help("offset"))
    return parser


def window(args: argparse.Namespace) -> dict:
    given = {"limit": getattr(args, "limit", None), "offset": getattr(args, "offset", None)}
    return {key: value for key, value in given.items() if value is not None}
