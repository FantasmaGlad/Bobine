from __future__ import annotations

from typing import Any

from app.api.contract import DEFAULT_CHANNEL, OVERRIDE_ACTIONS, SCHEDULE_CHANNELS, SCHEDULE_TARGETS

from .model import Arg, Call, Spec, UsageError
from .route import PAGE, route


def _schedule_body(args, base: dict | None = None) -> dict:
    body = dict(base or {})
    if getattr(args, "target_type", None):
        body["target_type"], body["target_id"] = args.target_type, args.target_id
    if getattr(args, "channel", None):
        body["channel"] = args.channel
    if args.at and (args.days or args.time):
        raise UsageError("--at (one-off) and --days/--time (recurring) are mutually exclusive")
    if args.at:
        body.update(schedule_type="once", run_at=args.at, days_of_week=None, time_of_day=None)
    elif args.days or args.time:
        days = [int(d) for d in args.days.split(",")] if args.days else body.get("days_of_week")
        if not days or not (args.time or body.get("time_of_day")):
            raise UsageError("a recurring schedule needs --days (0 Monday to 6 Sunday) and --time HH:MM")
        body.update(schedule_type="recurring", days_of_week=days, time_of_day=args.time or body.get("time_of_day"), run_at=None)
    if args.end is not None:
        body["end_time"] = args.end
    if args.all_day:
        body["is_24_7"] = True
    if args.active:
        body["active"] = True
    if args.inactive:
        body["active"] = False
    return body


def _schedule_add(client, args) -> Call:
    body = {"channel": DEFAULT_CHANNEL, "active": True}
    body = _schedule_body(args, body)
    if "schedule_type" not in body:
        raise UsageError("give --at (one-off) or --days and --time (recurring)")
    return Call("POST", "/api/schedule", body)


def _schedule_set(client, args) -> Call:
    current = client.request("GET", f"/api/schedule/{args.schedule_id}")
    base = {key: current.get(key) for key in ("target_type", "target_id", "channel", "schedule_type", "run_at", "days_of_week",
                                              "time_of_day", "active", "end_time", "is_24_7")}
    return Call("PUT", f"/api/schedule/{args.schedule_id}", _schedule_body(args, base))


def _override(client, args) -> Call:
    body: dict[str, Any] = {"occurrence_date": args.date, "action": args.action}
    if args.action == "replaced":
        if not args.replace_type or args.replace_id is None:
            raise UsageError("--action replaced needs --replace-type and --replace-id")
        body.update(replacement_target_type=args.replace_type, replacement_target_id=args.replace_id)
    return Call("POST", f"/api/schedule/{args.schedule_id}/overrides", body)



SCHEDULE_OPTIONS = (
    Arg(("--at",), "ISO 8601 date and time of a one-off schedule (2026-12-24T09:00:00+01:00)"),
    Arg(("--days",), "days of a recurrence, from 0 (Monday) to 6 (Sunday), comma-separated"),
    Arg(("--time",), "time of a recurrence, HH:MM"),
    Arg(("--end",), "end of the radio window, HH:MM"),
    Arg(("--all-day",), "radio: all day (24 hours a day)", action="store_true"),
    Arg(("--active",), "enable the schedule", action="store_true"),
    Arg(("--inactive",), "disable it", action="store_true"),
)



SPECS: tuple[Spec, ...] = (
    Spec("schedule", "add", "create a schedule (one-off or recurring)", _schedule_add, ("POST /api/schedule",),
         (Arg(("target_type",), "what is played", choices=SCHEDULE_TARGETS), Arg(("target_id",), "identifier of the video or the playlist", int),
          Arg(("--channel",), "channel (wired by default)", choices=SCHEDULE_CHANNELS), *SCHEDULE_OPTIONS),
         lambda p, a: f"Schedule {p.get('id')} created ({p.get('channel')})."),
    Spec("schedule", "set", "change a schedule (fields not given stay)", _schedule_set, ("PUT /api/schedule/{schedule_id}",),
         (Arg(("schedule_id",), "schedule identifier", int), *SCHEDULE_OPTIONS),
         lambda p, a: f"Schedule {a.schedule_id} updated.", needs_one_of=("at", "days", "time", "end", "all_day", "active", "inactive")),
    Spec("schedule", "rm", "delete a schedule", lambda c, a: Call("DELETE", f"/api/schedule/{a.schedule_id}"),
         ("DELETE /api/schedule/{schedule_id}",), (Arg(("schedule_id",), "schedule identifier", int),),
         lambda p, a: f"Schedule {a.schedule_id} deleted.", confirm="Delete the schedule {schedule_id}?"),
    Spec("schedule", "override", "cancel or replace an occurrence of a recurring schedule", _override,
         ("POST /api/schedule/{schedule_id}/overrides",),
         (Arg(("schedule_id",), "schedule identifier", int), Arg(("--date",), "day of the occurrence, YYYY-MM-DD"),
          Arg(("--action",), "cancel or replace", choices=OVERRIDE_ACTIONS, default="cancelled"),
          Arg(("--replace-type",), "with replaced: what replaces it", choices=SCHEDULE_TARGETS, dest="replace_type"),
          Arg(("--replace-id",), "with replaced: identifier of the replacement", int, dest="replace_id")),
         lambda p, a: f"Exception {p.get('id')} created for {a.date}.", needs_one_of=("date",)),
    Spec("schedule", "override-rm", "restore an occurrence (remove its exception)",
         lambda c, a: Call("DELETE", f"/api/schedule/{a.schedule_id}/overrides/{a.override_id}"),
         ("DELETE /api/schedule/{schedule_id}/overrides/{override_id}",),
         (Arg(("schedule_id",), "schedule identifier", int), Arg(("override_id",), "exception identifier", int)),
         lambda p, a: "Occurrence restored."),
    route("schedule", "occurrences", "GET", "/api/schedule/occurrences", "occurrences between two dates (ISO 8601)",
          query=("start", "end", "channel=" + "|".join(SCHEDULE_CHANNELS)) + PAGE, pos=("start", "end")),
)
