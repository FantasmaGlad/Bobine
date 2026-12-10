"""Commande `bobine output` : état, mode affiché et commandes de lecture et de radio d'une sortie."""
from __future__ import annotations

import argparse

from app.api.contract import CHANNELS, DISPLAY_OUTPUTS

from .client import Client
from .core import EXIT_OK, Output, parse_params, segment
from .paging import paged, window

_OUTPUT = "playback output"


def _title(state: dict) -> str:
    current = state.get("current_video") or state.get("current_audio_course") or state.get("current_background") or state.get("current_track")
    return (current or {}).get("title") or "-"


def output_line(output: dict) -> str:
    playback, radio = output.get("playback") or {}, output.get("radio") or {}
    return (f"{output['id']} ({output.get('label')}): mode {output.get('mode')}, playback {playback.get('state')} {_title(playback)}, "
            f"radio {radio.get('state')} {_title(radio)}")


def queue_text(client: Client, args: argparse.Namespace, page: list) -> str:
    first = getattr(args, "offset", None) or 0
    total = (client.request("GET", f"/api/outputs/{segment(args.output)}").get("radio") or {}).get("queue_length")
    shown = f"ranks {first} to {first + len(page) - 1}" if page else "no track at this rank"
    return "\n".join([f"{shown} of {total} track(s)", *(f"{first + rank} {track.get('title') or '-'}" for rank, track in enumerate(page))])


def cmd_output(client: Client, out: Output, args: argparse.Namespace) -> int:
    action = args.output_action
    if action == "list":
        payload = client.request("GET", "/api/outputs")
        out.result(payload, "\n".join(output_line(output) for output in payload or []))
        return EXIT_OK
    if action == "queue":
        payload = client.request("GET", f"/api/outputs/{segment(args.output)}/radio/queue", query=window(args))
        out.result(payload, None if out.json else queue_text(client, args, payload or []))
        return EXIT_OK
    if action == "get":
        payload = client.request("GET", f"/api/outputs/{segment(args.output)}")
    elif action == "mode":
        payload = client.request("PUT", f"/api/outputs/{segment(args.output)}/mode", body={"mode": args.mode})
    else:
        payload = client.request("POST", f"/api/outputs/{segment(args.output)}/{action}/{segment(args.action)}",
                                 body=parse_params(args.params))
    out.result(payload, output_line(payload))
    return EXIT_OK


def add_output_command(sub, common: argparse.ArgumentParser) -> None:
    command = sub.add_parser("output", parents=[common], help="playback outputs: state, displayed mode, playback and radio")
    actions = command.add_subparsers(dest="output_action", required=True)
    actions.add_parser("list", parents=[common], help="each output: mode, playback and radio")
    actions.add_parser("get", parents=[common], help="full state of an output").add_argument("output", choices=CHANNELS, help=_OUTPUT)
    paged(actions.add_parser("queue", parents=[common], help="radio queue of an output, by page")).add_argument(
        "output", choices=CHANNELS, help=_OUTPUT)
    mode = actions.add_parser("mode", parents=[common], help="switch the displayed mode of an output")
    mode.add_argument("output", choices=CHANNELS, help=_OUTPUT)
    mode.add_argument("mode", choices=DISPLAY_OUTPUTS, help="mode to display")
    for name, help_text in (("playback", "playback command of an output"), ("radio", "radio command of an output")):
        control = actions.add_parser(name, parents=[common], help=help_text,
                                     description="Same actions as the WebSocket of the interface; parameters as key=value.")
        control.add_argument("output", choices=CHANNELS, help=_OUTPUT)
        control.add_argument("action", help="ex. play, pause, stop, seek, volume, load")
        control.add_argument("params", nargs="*", metavar="key=value", help="parameters of the action")
    command.set_defaults(run=cmd_output)
