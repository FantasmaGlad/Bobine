"""Analyseur d'arguments : options communes et arbre des commandes."""

from __future__ import annotations

import argparse

from app.api.contract import (
    DASHBOARD_CHANNELS,
    DASHBOARD_PERIODS,
    HISTORY_PERIODS,
    LOG_LEVELS,
    LOG_SOURCES,
    SCHEDULE_CHANNELS,
    SORT_ORDERS,
    VIDEO_SORT_FIELDS,
)

from .client import Client, local_version
from .completion import completion_script
from .config import cmd_backup, cmd_config, cmd_restore, cmd_settings
from .control import OPEN_PAGES, cmd_api, cmd_diagnose, cmd_open, cmd_update, cmd_update_status
from .core import DEFAULT_TIMEOUT, EXIT_OK, Output
from .declared import add_import_commands, add_spec_commands
from .paging import paged
from .output import add_output_command
from .specs.fields import field_help
from .read import cmd_devices, cmd_imports, cmd_library, cmd_logs, cmd_metrics, cmd_playlists, cmd_reference, cmd_schedule, cmd_status, cmd_storage, cmd_version


def _add_common_options(parser: argparse.ArgumentParser, *, suppress_defaults: bool = False) -> None:
    default = argparse.SUPPRESS if suppress_defaults else None
    parser.add_argument("--host", default=default, help="machine to control (default: 127.0.0.1, or BOBINE_HOST)")
    parser.add_argument("--port", type=int, default=default, help="port of Bobine (default: real port of the local machine, or BOBINE_PORT)")
    parser.add_argument("--timeout", type=float, default=default, metavar="SECONDS",
                        help=f"timeout of a request (default: {DEFAULT_TIMEOUT:g} s, or BOBINE_TIMEOUT)")
    parser.add_argument("--json", action="store_true", default=argparse.SUPPRESS if suppress_defaults else False,
                        help="raw JSON response on stdout")
    parser.add_argument("-v", "--verbose", action="count", default=argparse.SUPPRESS if suppress_defaults else 0,
                        help="detail on stderr (-vv: requests and responses)")
    parser.add_argument("-q", "--quiet", action="store_true", default=argparse.SUPPRESS if suppress_defaults else False,
                        help="errors only")
    parser.add_argument("--no-color", action="store_true", default=argparse.SUPPRESS if suppress_defaults else False,
                        help="without color (also: NO_COLOR variable)")


def _add_health(sub, common: argparse.ArgumentParser) -> None:
    sub.add_parser("status", parents=[common], help="health and current playback").set_defaults(run=cmd_status)
    diagnose = sub.add_parser("diagnose", parents=[common], help="typed diagnosis (exit code 1 if a problem is found)")
    diagnose.add_argument("--auto-fix", action="store_true", help="fix what can be fixed without risk (stuck import, unused native component)")
    diagnose.add_argument("--yes", action="store_true", help="with --auto-fix: really apply")
    diagnose.set_defaults(run=cmd_diagnose)


def _add_catalog(sub, common: argparse.ArgumentParser) -> None:
    library = sub.add_parser("library", parents=[common], help="video library")
    library_sub = library.add_subparsers(dest="library_action", required=True)
    library_list = library_sub.add_parser("list", parents=[common], help="list the videos")
    library_list.add_argument("--search", help=field_help("q"))
    library_list.add_argument("--program", help=field_help("program"))
    library_list.add_argument("--release", help=field_help("release"))
    library_list.add_argument("--sort-by", dest="sort_by", choices=VIDEO_SORT_FIELDS, default="imported_at", help="sort field")
    library_list.add_argument("--order", choices=SORT_ORDERS, default="desc", help="ascending or descending order")
    paged(library_list)
    library_get = library_sub.add_parser("get", parents=[common], help="detail of a video")
    library_get.add_argument("video_id", type=int, help=field_help("video_id"))
    library.set_defaults(run=cmd_library)
    playlists = sub.add_parser("playlists", parents=[common], help="video playlists")
    playlists_sub = playlists.add_subparsers(dest="playlists_action", required=True)
    paged(playlists_sub.add_parser("list", parents=[common], help="list the playlists"))
    playlists_get = playlists_sub.add_parser("get", parents=[common], help="detail of a playlist")
    playlists_get.add_argument("playlist_id", type=int, help=field_help("playlist_id"))
    playlists.set_defaults(run=cmd_playlists)
    schedule = sub.add_parser("schedule", parents=[common], help="playback schedule")
    schedule_sub = schedule.add_subparsers(dest="schedule_action", required=True)
    channels = SCHEDULE_CHANNELS
    schedule_list = schedule_sub.add_parser("list", parents=[common], help="list the schedules")
    schedule_list.add_argument("--channel", choices=channels, help=field_help("channel"))
    paged(schedule_list)
    schedule_next = schedule_sub.add_parser("next", parents=[common], help="next occurrence")
    schedule_next.add_argument("--channel", choices=channels, help=field_help("channel"))
    schedule_get = schedule_sub.add_parser("get", parents=[common], help="detail of a schedule")
    schedule_get.add_argument("schedule_id", type=int, help="schedule identifier")
    schedule.set_defaults(run=cmd_schedule)


def _add_machine(sub, common: argparse.ArgumentParser) -> None:
    devices = sub.add_parser("devices", parents=[common], help="devices of the machine")
    devices_sub = devices.add_subparsers(dest="devices_action", required=True)
    for name, help_text in (
        ("status", "driver state"), ("audio", "audio outputs"), ("bluetooth", "Bluetooth state and known devices"),
        ("topology", "device map"),
    ):
        devices_sub.add_parser(name, parents=[common], help=help_text)
    devices.set_defaults(run=cmd_devices)
    storage = sub.add_parser("storage", parents=[common], help="external storage")
    storage_sub = storage.add_subparsers(dest="storage_action", required=True)
    for name, help_text in (
        ("status", "state of the storage service"), ("volumes", "removable drives"), ("portable", "phones"),
    ):
        storage_sub.add_parser(name, parents=[common], help=help_text)
    storage_browse = storage_sub.add_parser("browse", parents=[common], help="browse a drive")
    storage_browse.add_argument("key", help=field_help("key"))
    storage_browse.add_argument("--path", default="", help="directory to browse, from the root of the drive")
    storage_browse.add_argument("--limit", type=int, default=200, help="maximum number of entries")
    storage_browse.add_argument("--offset", type=int, default=0, help=field_help("offset"))
    storage_browse.add_argument("--show-hidden", dest="show_hidden", action="store_true", help="show hidden files")
    storage_browse.add_argument("--media-only", dest="media_only", action="store_true", help="show media only")
    storage.set_defaults(run=cmd_storage)
    metrics = sub.add_parser("metrics", parents=[common], help="metrics and telemetry")
    metrics_sub = metrics.add_subparsers(dest="metrics_action", required=True)
    metrics_dashboard = metrics_sub.add_parser("dashboard", parents=[common], help="playback sessions and hours")
    metrics_dashboard.add_argument("--period", choices=DASHBOARD_PERIODS, default="30d", help="covered period")
    metrics_dashboard.add_argument("--channel", choices=DASHBOARD_CHANNELS, default="all", help=field_help("channel"))
    metrics_sub.add_parser("system", parents=[common], help="current hardware telemetry")
    metrics_history = metrics_sub.add_parser("history", parents=[common], help="history of a metric")
    metrics_history.add_argument("--metric", default="cpu", help="metric, e.g. cpu, cpu_temp, gpu, gpu_temp, memory, storage, power")
    metrics_history.add_argument("--period", choices=HISTORY_PERIODS, default="1h", help="covered period")
    metrics.set_defaults(run=cmd_metrics)


def _add_activity(sub, common: argparse.ArgumentParser) -> None:
    imports = sub.add_parser("imports", parents=[common], help="import queue and import chain")
    imports_sub = imports.add_subparsers(dest="imports_action", required=True)
    paged(imports_sub.add_parser("list", parents=[common], help="current and recent import jobs"))
    imports_cancel = imports_sub.add_parser("cancel", parents=[common], help="cancel a job")
    imports_cancel.add_argument("job_id", help="job identifier (bobine imports list)")
    imports_sub.add_parser("diagnose", parents=[common], help="diagnosis of the import chain")
    imports.set_defaults(run=cmd_imports)


def _add_live(sub, common: argparse.ArgumentParser) -> None:
    logs = sub.add_parser("logs", parents=[common], help="read the logs")
    logs.add_argument("--source", choices=LOG_SOURCES, default="technical", help="technical log or activity log")
    logs.add_argument("--level", choices=LOG_LEVELS, help="minimum level")
    logs.add_argument("--since", help="ISO 8601 date with time zone, e.g. 2026-11-05T08:00:00Z")
    logs.add_argument("--limit", type=int, default=200, help="maximum number of entries")
    logs.set_defaults(run=cmd_logs)

    add_output_command(sub, common)


def _add_settings(sub, common: argparse.ArgumentParser) -> None:
    config = sub.add_parser("config", parents=[common], help="configuration as JSON files")
    config_sub = config.add_subparsers(dest="config_action", required=True)
    export = config_sub.add_parser("export", parents=[common], help="export (one file per type of setting)")
    export.add_argument("directory", nargs="?", help="destination directory (otherwise stdout)")
    export.add_argument("--file", dest="name", help="a single file, e.g. schedule-cable.json")
    apply = config_sub.add_parser("apply", parents=[common], help="apply files (dry run without --yes)")
    apply.add_argument("paths", nargs="+", metavar="file-or-directory", help="JSON files or directories written by 'config export'")
    apply.add_argument("--yes", action="store_true", help="really apply")
    apply.add_argument("--include-machine", action="store_true", help="also apply machine.json")
    config.set_defaults(run=cmd_config)

    settings = sub.add_parser("settings", parents=[common], help="read or change a setting")
    settings_sub = settings.add_subparsers(dest="settings_action", required=True)
    get = settings_sub.add_parser("get", parents=[common], help="read a setting, or all")
    get.add_argument("key", nargs="?", help="setting key (absent: all)")
    put = settings_sub.add_parser("set", parents=[common], help="change one or more settings")
    put.add_argument("pairs", nargs="+", metavar="key=value", help="settings to write")
    settings.set_defaults(run=cmd_settings)

    update = sub.add_parser("update", parents=[common], help="updates")
    update_sub = update.add_subparsers(dest="update_action", required=True)
    update_sub.add_parser("check", parents=[common], help="look for an update").set_defaults(run=cmd_update)
    install = update_sub.add_parser("apply", parents=[common], help="install the available update")
    install.add_argument("--yes", action="store_true", help="confirm (Bobine restarts)")
    install.set_defaults(run=cmd_update)
    update_sub.add_parser("status", parents=[common], help="step of the update in progress").set_defaults(run=cmd_update_status)

    settings_backup = settings_sub.add_parser("backup", parents=[common], help="write a backup (zip) of the database and the configuration")
    settings_backup.add_argument("file", help="file to create (nothing is overwritten)")
    settings_backup.set_defaults(run=cmd_backup)
    settings_restore = settings_sub.add_parser("restore", parents=[common], help="restore a backup (replaces the database, restarts Bobine)")
    settings_restore.add_argument("file", help="backup written by 'settings backup'")
    settings_restore.add_argument("--yes", action="store_true", help="confirm")
    settings_restore.set_defaults(run=cmd_restore)


def _add_raw(sub, common: argparse.ArgumentParser) -> None:
    api = sub.add_parser("api", parents=[common], help="call a route of the API directly (what no command covers)")
    api.add_argument("method", choices=("GET", "POST", "PUT", "PATCH", "DELETE"), help="HTTP method")
    api.add_argument("path", help="route path, /api/...")
    api.add_argument("--query", action="append", metavar="key=value", help="query parameter (repeatable)")
    api.add_argument("--body", help="JSON body: text, @file or - (standard input)")
    api.add_argument("--yes", action="store_true", help="confirm a write")
    api.set_defaults(run=cmd_api)


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    _add_common_options(common)
    sub_common = argparse.ArgumentParser(add_help=False)
    _add_common_options(sub_common, suppress_defaults=True)

    parser = argparse.ArgumentParser(
        prog="bobine", parents=[common], description="Control and diagnose Bobine.",
        epilog="Exit codes: 0 success, 1 error or problem found, 2 usage, 3 unreachable, 4 refusal.",
    )
    parser.add_argument("-V", "--version", action="version", version=f"bobine {local_version()}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")

    _add_health(sub, sub_common)
    _add_catalog(sub, sub_common)
    _add_machine(sub, sub_common)
    _add_activity(sub, sub_common)
    _add_live(sub, sub_common)
    _add_settings(sub, sub_common)
    _add_raw(sub, sub_common)

    add_spec_commands(sub, sub_common)
    add_import_commands(sub, sub_common)

    completion = sub.add_parser("completion", parents=[sub_common], help="completion script for bash, zsh or fish")
    completion.add_argument("shell", choices=("bash", "zsh", "fish"), help="shell of the script")
    completion.set_defaults(run=cmd_completion)

    open_page = sub.add_parser("open", parents=[sub_common], help="open a page of Bobine in the browser (real port)")
    open_page.add_argument("page", nargs="?", default="admin", help=", ".join(OPEN_PAGES))
    open_page.set_defaults(run=cmd_open)

    sub.add_parser("version", parents=[sub_common], help="version of this command and of the targeted server").set_defaults(run=cmd_version)
    sub.add_parser("reference", parents=[sub_common], help="routes and commands of the targeted server, for its version").set_defaults(run=cmd_reference)
    return parser


def cmd_completion(client: Client | None, out: Output, args: argparse.Namespace) -> int:
    print(completion_script(args.shell, build_parser()), end="")
    return EXIT_OK
