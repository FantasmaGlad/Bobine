import pytest
from fastapi.testclient import TestClient

from app.api.contract import SETTING_BOUNDS
from app.database import init_db
from app.main import app
from app.settings.model import PORTABLE_SETTINGS, SETTINGS, SettingsUpdate

CHOSEN = sorted(key for key, setting in SETTINGS.items() if setting.choices is not None)


def test_the_request_model_and_the_table_list_the_same_settings():
    assert set(SettingsUpdate.model_fields) == set(SETTINGS)


@pytest.mark.parametrize("key", sorted(SETTINGS))
def test_the_request_model_types_a_setting_as_the_table_says(key):
    accepted = SettingsUpdate.model_json_schema()["properties"][key]["anyOf"][0]["type"]
    assert accepted == ("integer" if SETTINGS[key].kind == "number" else "string")


def test_every_bounded_setting_is_a_number():
    assert {SETTINGS[key].kind for key in SETTING_BOUNDS} == {"number"}


def test_a_default_is_a_value_the_setting_admits():
    assert [key for key in CHOSEN if SETTINGS[key].default not in (None, *SETTINGS[key].choices)] == []


def test_a_flag_admits_true_and_false_only():
    assert {setting.choices for setting in SETTINGS.values() if setting.kind == "flag"} == {("true", "false")}


def test_every_portable_setting_is_exported():
    init_db()
    exported = TestClient(app).get("/api/config/export/settings.json").json()["settings"]
    assert list(exported)[:len(PORTABLE_SETTINGS)] == list(PORTABLE_SETTINGS)


@pytest.mark.parametrize("key", CHOSEN)
def test_a_value_outside_the_choices_is_refused_with_the_message_of_the_table(key):
    init_db()
    answer = TestClient(app).put("/api/settings", json={key: "hors-liste"})
    assert (answer.status_code, answer.json()["detail"]["message"]) == (422, SETTINGS[key].refusal)
