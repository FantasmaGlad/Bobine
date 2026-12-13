import xml.etree.ElementTree as ET
from pathlib import Path

RES = Path(__file__).resolve().parents[3] / "android/app/src/main/res"
LOCALES = ("values", "values-fr")


def _strings(folder: str) -> dict[str, ET.Element]:
    return {node.get("name"): node for node in ET.parse(RES / folder / "strings.xml").getroot().iter("string")}


def test_each_locale_translates_every_translatable_string():
    default = {name for name, node in _strings("values").items() if node.get("translatable") != "false"}
    for folder in LOCALES[1:]:
        assert set(_strings(folder)) == default, folder


def test_untranslatable_strings_live_only_in_the_default_locale():
    fixed = {name for name, node in _strings("values").items() if node.get("translatable") == "false"}
    for folder in LOCALES[1:]:
        assert not fixed & set(_strings(folder)), folder


def test_no_string_is_empty():
    for folder in LOCALES:
        assert all((node.text or "").strip() for node in _strings(folder).values()), folder
