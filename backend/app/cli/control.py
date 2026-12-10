"""Commandes d'action : lecture, diagnostic, mise à jour, ouverture d'une page, appel direct d'une route."""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from app.quick_actions import QUICK_ACTIONS

from .client import Client
from .core import EXIT_ERROR, EXIT_OK, EXIT_USAGE, CliError, Output, parse_params, segment


def _apply_fix(client: Client, fix: dict) -> list[str]:
    action = fix.get("action")
    if action == "cancel_import_jobs":
        done = []
        for job_id in fix.get("job_ids") or []:
            client.request("DELETE", f"/api/import-jobs/{segment(job_id)}", accept_status=frozenset({404}))
            done.append(f"import {str(job_id)[:8]} cancelled")
        return done
    if action == "set_settings":
        client.request("PUT", "/api/settings", body=fix.get("settings") or {})
        return ["setting " + ", ".join(f"{k}={v}" for k, v in (fix.get("settings") or {}).items())]
    raise CliError(f"unknown fix: {action!r} (command version different from the server version?)", EXIT_ERROR)


def cmd_diagnose(client: Client, out: Output, args: argparse.Namespace) -> int:
    report = client.request("GET", "/api/diagnostics/system")
    colors = {"critical": "red", "warning": "yellow", "info": "dim"}
    lines = [f"Status: {report['status']}"]
    fixable = [p for p in report["problems"] if p.get("fix")]
    for problem in report["problems"]:
        lines.append(f"  {out.paint(problem['severity'], colors[problem['severity']])} {problem['code']}: {problem['message']}")
        lines.append(f"    remedy: {problem['remedy']}")
        if problem.get("fix"):
            lines.append("    fixable with --auto-fix --yes" if args.auto_fix else "    fixable: bobine diagnose --auto-fix")
    if out.verbosity >= 1:
        lines += [f"  probe {c['name']}: {c['status']}" + (f" ({c['detail']})" if c.get("detail") else "") for c in report["checks"]]
    if args.auto_fix:
        if not fixable:
            lines.append("Nothing to fix automatically.")
        elif not args.yes:
            lines.append(f"{len(fixable)} possible fix(es): run again with --yes to apply them.")
        else:
            applied = []
            for problem in fixable:
                applied += [f"{problem['code']}: {step}" for step in _apply_fix(client, problem["fix"])]
            lines += [f"fixed: {step}" for step in applied]
            report = client.request("GET", "/api/diagnostics/system")
            lines.append(f"Status after the fix: {report['status']} ({len(report['problems'])} finding(s) left)")
    out.result(report, "\n".join(lines))
    return EXIT_OK if report["status"] == "ok" else EXIT_ERROR


def cmd_update(client: Client, out: Output, args: argparse.Namespace) -> int:
    if args.update_action == "check":
        info = client.request("GET", "/api/updates/check", query={"refresh": 1})
        if info.get("online") is False:
            out.result(info, f"Check impossible: {info.get('message') or info.get('error_code')}")
            return EXIT_ERROR
        human = (f"Update available: {info.get('latest_version')}" if info.get("has_update")
                 else f"Up to date ({info.get('current_version')})")
        out.result(info, human)
        return EXIT_OK
    if not args.yes:
        raise CliError("the update restarts Bobine: add --yes to confirm", EXIT_USAGE)
    out.result(client.request("POST", "/api/updates/apply"), "Update started (progress: bobine update status).")
    return EXIT_OK


def cmd_update_status(client: Client, out: Output, args: argparse.Namespace) -> int:
    status = client.request("GET", "/api/updates/status")
    out.result(status, f"{status.get('step')} {status.get('percent') or ''} {status.get('message') or ''}".strip())
    return EXIT_ERROR if status.get("step") == "failed" else EXIT_OK


DANGEROUS_ROUTES = (
    (re.compile(r"POST /api/settings/system/(reset|uninstall|reset-data|restart)"), "irreversible: from the interface only"),
    (re.compile(r"POST /api/settings/backup/restore"), "bobine settings restore FILE --yes"),
    (re.compile(r"POST /api/storage/format/execute"), "formatting assistant of the interface"),
    (re.compile(r"POST /api/updates/apply"), "bobine update apply --yes"),
    (re.compile(r"POST /api/config/apply"), "bobine config apply DIRECTORY --yes"),
)
_API_PATH = re.compile(r"^/api/[A-Za-z0-9_./{}%~-]+$")


def cmd_api(client: Client, out: Output, args: argparse.Namespace) -> int:
    """`bobine api METHODE /api/chemin` : n'importe quelle route de l'API, pour ce qu'aucune commande ne couvre encore."""
    method, path = args.method.upper(), args.path
    canonical = posixpath.normpath(urllib.parse.unquote(path))
    if not _API_PATH.fullmatch(path) or ".." in path.split("/") or ".." in canonical.split("/"):
        raise CliError("invalid path: /api/... expected, without ?, # or .. (parameters go through --query)", EXIT_USAGE)
    for pattern, hint in DANGEROUS_ROUTES:
        if pattern.fullmatch(f"{method} {canonical}"):
            raise CliError(f"{method} {path} is not offered by bobine api ({hint}).", EXIT_USAGE)
    if method != "GET" and not args.yes:
        raise CliError(f"{method} {path} changes Bobine: run again with --yes to confirm.", EXIT_USAGE)
    body = None
    if args.body is not None:
        try:
            raw = sys.stdin.read() if args.body == "-" else Path(args.body[1:]).read_text(encoding="utf-8") if args.body.startswith("@") else args.body
        except (OSError, UnicodeDecodeError) as exc:
            raise CliError(f"unreadable JSON body: {exc}", EXIT_USAGE) from exc
        try:
            body = json.loads(raw)
        except ValueError as exc:
            raise CliError(f"unreadable JSON body: {exc}", EXIT_USAGE) from exc
    query = parse_params(args.query or [])
    payload = client.request(method, path, query=query or None, body=body)
    out.json = True
    out.result(payload)
    return EXIT_OK


OPEN_PAGES = {**{action.id: action.path for action in QUICK_ACTIONS}, "kiosk": "/kiosk", "radio": "/radio", "signage": "/signage"}


def cmd_open(client: Client, out: Output, args: argparse.Namespace) -> int:
    """Ouvre une page dans le navigateur, sur le port réel de cette machine (raccourcis du bureau, sans port écrit en dur)."""
    import webbrowser

    if args.page not in OPEN_PAGES:
        raise CliError(f"unknown page: {args.page} ({', '.join(OPEN_PAGES)}).", EXIT_USAGE)
    url = client.base + OPEN_PAGES[args.page]
    if not webbrowser.open(url):
        raise CliError(f"no browser could be opened; address: {url}")
    out.result({"url": url}, url)
    return EXIT_OK
