import argparse

import pytest

from app.cli.parser import build_parser
from app.cli.specs.route import route

BARE = {"", "bool", "int", "float", "str", "ints", "strs", "json", "fichier(s)"}


def _entries(parser, words=()):
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            helps = {choice.dest: choice.help for choice in action._choices_actions}
            for name, child in action.choices.items():
                yield " ".join((*words, name)), name, helps.get(name) or ""
                yield from _entries(child, (*words, name))
        elif words and not isinstance(action, (argparse._HelpAction, argparse._VersionAction)):
            yield " ".join(words), action.dest, action.help or ""


def _says_nothing(name, text):
    bare = text.strip().lower()
    return bare in BARE or bare in (name, name.replace("_", "-"))


def test_every_command_and_option_explains_itself():
    silent = sorted(f"{where} {name}" for where, name, text in _entries(build_parser()) if _says_nothing(name, text))
    assert silent == []


def test_the_kind_of_a_field_shows_in_its_help():
    spec = route("x", "set", "PUT", "/api/x/{video_id}", "aide", body=("enabled:bool", "tags:strs"),
                 helps={"video_id": "vidéo visée"})
    assert {arg.flags[0]: arg.help for arg in spec.arguments} == {
        "video_id": "vidéo visée",
        "--enabled": "actif (on/off)",
        "--tags": "étiquettes, qui remplacent les actuelles (liste séparée par des virgules)",
    }


def test_a_field_without_help_is_refused():
    with pytest.raises(ValueError, match="champ sans aide : nowhere"):
        route("x", "list", "GET", "/api/x", "aide", query=("nowhere",))


def test_a_help_for_no_field_is_refused():
    with pytest.raises(ValueError, match="aide sans champ : other"):
        route("x", "list", "GET", "/api/x", "aide", query=("limit:int",), helps={"other": "texte"})
