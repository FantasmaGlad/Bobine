from __future__ import annotations

from typing import Any

from .model import Arg, Call, Spec
from .route import route


def _table(payload: Any, _args: Any) -> str:
    overrides = payload.get("overrides", {})
    rows = [f"{source}  {' > '.join(actions)}{'  (custom)' if source in overrides else ''}"
            for source, actions in sorted(payload.get("bindings", {}).items())]
    disabled = [f"{source}  disabled" for source, actions in sorted(overrides.items()) if not actions]
    return "\n".join(rows + disabled)


SPECS: tuple[Spec, ...] = (
    route("inputs", "list", "GET", "/api/settings/inputs", "inputs (keyboard, remote, gamepad) and their actions",
          human=_table),
    route("inputs", "set", "PATCH", "/api/settings/inputs",
          "bind an input (key:<key>, code:<n>, pad:<n>) to actions, in order of preference",
          body=("input", "actions:strs"), pos=("input", "actions"), human=_table),
    Spec("inputs", "off", "disable an input",
         lambda _client, args: Call("PATCH", "/api/settings/inputs", {"input": args.input, "actions": []}),
         ("PATCH /api/settings/inputs",), (Arg(("input",), "input to disable"),), _table),
    route("inputs", "default", "PATCH", "/api/settings/inputs", "restore the default value of an input",
          body=("input",), pos=("input",), human=_table),
    route("inputs", "reset", "DELETE", "/api/settings/inputs", "restore the default table for all inputs",
          confirm="Restore the default table for all inputs?", human=_table),
)
