import asyncio
import copy

import pytest
from fastapi.testclient import TestClient

from app import config_mirror
from app import config_builders
from app.config_apply.context import ConfigErrors
from app.config_apply.runner import apply as apply_configuration
from app.database import SessionLocal
from app.main import app
from app.models import Playlist, RadioAnnouncement, Schedule, Setting


@pytest.fixture(autouse=True)
def _quiet_effects(monkeypatch):
    synced = []
    monkeypatch.setattr("app.scheduling.jobs.sync_schedule_job", lambda schedule: synced.append(schedule.channel))
    monkeypatch.setattr("app.scheduling.jobs.remove_schedule_job", lambda schedule_id: None)
    monkeypatch.setattr(config_mirror, "schedule_mirror", lambda: None)
    return synced


def _export():
    with SessionLocal() as db:
        files = config_builders.export_all(db)
    files.pop("machine.json")
    return files


def _apply(files, dry_run=False, include_machine=False):
    with SessionLocal() as db:
        return asyncio.run(apply_configuration(db, files, dry_run=dry_run, include_machine=include_machine))


def test_round_trip_has_no_difference(single_names):
    result = _apply(_export(), dry_run=True)
    assert result["changes"] == {}
    assert _apply(_export())["applied"] is True
    assert _export() == _export()


def test_dry_run_reports_the_difference_and_writes_nothing(single_names):
    files = _export()
    files["settings.json"]["settings"]["theme"] = "menthe"
    result = _apply({"settings.json": files["settings.json"]}, dry_run=True)
    assert result["applied"] is False
    assert any('"theme": "menthe"' in line for line in result["changes"]["settings.json"])
    with SessionLocal() as db:
        assert db.query(Setting).filter(Setting.key == "theme", Setting.value == "menthe").first() is None


def test_playlists_are_created_and_referenced_by_name(single_names, _quiet_effects):
    files = _export()
    files["playlists/video.json"]["playlists"].append({"name": "Mardi", "videos": [{"title": "RPM 110", "file": "rpm-110.mp4"}]})
    files["schedule/network.json"]["schedules"] = [{
        "target": {"type": "playlist", "name": "Mardi"}, "type": "recurring", "active": True,
        "recurrence": {"days_of_week": [1], "time": "19:00"},
    }]
    _apply({name: files[name] for name in ("playlists/video.json", "schedule/network.json")})
    with SessionLocal() as db:
        mardi = db.query(Playlist).filter(Playlist.name == "Mardi").one()
        assert [item.video.title for item in mardi.items] == ["RPM 110"]
        schedule = db.query(Schedule).filter(Schedule.channel == "network").one()
        assert schedule.target_id == mardi.id
    assert _quiet_effects == ["network"]


def test_all_or_nothing_with_every_error_listed(single_names):
    files = _export()
    files["playlists/video.json"]["playlists"].append({"name": "Nouvelle", "videos": []})
    files["settings.json"]["settings"]["theme"] = "pas-un-theme"
    files["library/announcements.json"]["announcements"] = [{"description": "Inconnue", "enabled": False}]
    files["schedule/cable.json"]["schedules"][0]["recurrence"]["time"] = "25:00"
    with pytest.raises(ConfigErrors) as refused:
        _apply(files)
    joined = " | ".join(refused.value.errors)
    for expected in ("settings.json", "library/announcements.json", "schedule/cable.json"):
        assert expected in joined
    with SessionLocal() as db:
        assert db.query(Playlist).filter(Playlist.name == "Nouvelle").first() is None


def test_ambiguous_names_are_refused(library):
    legacy = _export()["schedule/cable.json"]
    for entry in legacy["schedules"]:
        entry.pop("uid", None)
        entry["target"].pop("uid", None)
    with pytest.raises(ConfigErrors) as refused:
        _apply({"schedule/cable.json": legacy})
    assert "plusieurs playlists « Lundi soir »" in " ".join(refused.value.errors)


def test_a_uid_disambiguates_two_playlists_with_the_same_name(library):
    result = _apply({"schedule/cable.json": _export()["schedule/cable.json"]})
    assert result["changes"] == {}


def test_announcements_toggle_and_machine_file_needs_consent(single_names):
    files = _export()
    files["library/announcements.json"]["announcements"][0]["enabled"] = False
    with SessionLocal() as db:
        machine = config_builders.build_machine(db)
    result = _apply({"library/announcements.json": files["library/announcements.json"], "machine.json": machine})
    assert result["skipped"] == ["machine.json"]
    with SessionLocal() as db:
        assert db.query(RadioAnnouncement).one().enabled is False


def test_an_unknown_machine_setting_is_refused(single_names):
    with SessionLocal() as db:
        machine = config_builders.build_machine(db)
    machine["machine"]["reglage_absent"] = True
    with pytest.raises(ConfigErrors) as refused:
        _apply({"machine.json": machine}, include_machine=True)
    assert any("réglage machine inconnu : reglage_absent" in error for error in refused.value.errors)


def test_api_refusal_lists_errors(single_names):
    client = TestClient(app)
    bad = copy.deepcopy(_export()["settings.json"])
    bad["kind"] = "autre"
    answer = client.post("/api/config/apply", json={"files": {"settings.json": bad, "inconnu.json": {}}})
    assert answer.status_code == 422
    assert answer.json()["detail"]["errors"] == ["fichier inconnu : inconnu.json"]
    answer = client.post("/api/config/apply", json={"files": {"settings.json": bad}})
    assert answer.status_code == 422 and "« kind »" in answer.json()["detail"]["errors"][0]
    preview = client.post("/api/config/apply", json={"files": {"settings.json": _export()["settings.json"]}})
    assert preview.status_code == 200 and preview.json()["applied"] is False


def test_default_ambiance_can_name_a_playlist_created_in_the_same_batch(single_names):
    files = _export()
    files["playlists/radio.json"]["playlists"].append({"name": "Mardi", "default": False, "tracks": []})
    files["outputs/radio.json"]["outputs"]["radio_cable"]["default_playlist"] = "Mardi"
    assert _apply({name: files[name] for name in ("outputs/radio.json", "playlists/radio.json")})["applied"]


@pytest.mark.parametrize("name, mutate, message", [
    ("library/announcements.json", lambda d: d.update(announcements=["bouteille"]), "document invalide"),
    ("playlists/video.json", lambda d: d["playlists"][0].update(video=d["playlists"][0].pop("videos")), "« videos » doit être une liste"),
    ("settings.json", lambda d: d["settings"].update(volume_defaut=42), "réglage inconnu : volume_defaut"),
    ("library/announcements.json", lambda d: d["announcements"][0].update(enabled="false"), "doit être un booléen"),
    ("schedule/cable.json", lambda d: d["schedules"][0]["recurrence"].update(time="19:00\n"), "recurrence invalide"),
    ("radio/announcement-rules.json", lambda d: d["rules"][0].update(times_of_day=["09:00\n"]), "times_of_day (liste d'horaires HH:MM) requis"),
])
def test_malformed_documents_are_refused_not_crashing(single_names, name, mutate, message):
    document = _export()[name]
    mutate(document)
    client = TestClient(app)
    answer = client.post("/api/config/apply?dry_run=false", json={"files": {name: document}})
    assert answer.status_code == 422
    assert message in " ".join(answer.json()["detail"]["errors"])
    with SessionLocal() as db:
        assert db.query(Playlist).filter(Playlist.name == "Lundi soir").one().items


def test_start_only_radio_settings_come_back_in_the_export(single_names):
    files = _export()
    wanted = files["settings.json"]["settings"]["radio"]["crossfade_seconds"] + 1
    files["settings.json"]["settings"]["radio"]["crossfade_seconds"] = wanted
    result = _apply({"settings.json": files["settings.json"]})
    assert result["restart_required"] == ["radio.crossfade_seconds"]
    assert _export()["settings.json"]["settings"]["radio"]["crossfade_seconds"] == wanted
    assert _apply({"settings.json": _export()["settings.json"]}, dry_run=True)["changes"] == {}


def _radio_windows(*windows):
    return [{"target": {"type": "radio_playlist", "name": "Ambiance"}, "type": "recurring", "active": True,
             "recurrence": {"days_of_week": days, "time": start, "end_time": end}} for days, start, end in windows]


def test_overlapping_radio_windows_of_an_output_are_refused(single_names):
    document = _export()["schedule/network.json"]
    document["schedules"] = _radio_windows(([0, 2], "08:00", "10:00"), ([2], "09:30", "11:00"))
    with pytest.raises(ConfigErrors) as refused:
        _apply({"schedule/network.json": document})
    assert "fenêtres radio qui se chevauchent : 08:00-10:00 et 09:30-11:00" in " ".join(refused.value.errors)


def test_a_radio_window_end_followed_by_a_newline_is_refused(single_names):
    document = _export()["schedule/network.json"]
    document["schedules"] = _radio_windows(([0], "08:00", "10:00\n"))
    with pytest.raises(ConfigErrors) as refused:
        _apply({"schedule/network.json": document})
    assert "end_time invalide" in " ".join(refused.value.errors)


def test_radio_windows_that_only_touch_are_applied(single_names):
    document = _export()["schedule/network.json"]
    document["schedules"] = _radio_windows(([0, 2], "08:00", "10:00"), ([2], "10:00", "11:00"), ([1], "09:00", "12:00"))
    assert _apply({"schedule/network.json": document})["applied"] is True


@pytest.mark.parametrize("name, mutate, refusal", [
    ("settings.json", lambda d: d["settings"].update(default_coach_background="Forêt"), "settings.json : fond invalide : 'Forêt'"),
    ("playlists/radio.json", lambda d: d["playlists"][0].update(tracks=["Morceau"]), "playlists/radio.json : morceau invalide : 'Morceau'"),
    ("playlists/audio.json", lambda d: d["playlists"][0]["tracks"][0].update(track="Piste"), "playlists/audio.json : piste invalide : 'Piste'"),
])
def test_a_reference_that_is_not_an_object_is_refused_by_name(single_names, name, mutate, refusal):
    document = _export()[name]
    mutate(document)
    with pytest.raises(ConfigErrors) as refused:
        _apply({name: document})
    assert refused.value.errors == [refusal]


def test_an_unexpected_shape_is_refused_without_the_text_of_the_exception(single_names, caplog):
    document = _export()["library/announcements.json"]
    document["announcements"] = ["bouteille"]
    with caplog.at_level("WARNING", logger="app.config_apply.runner"), pytest.raises(ConfigErrors) as refused:
        _apply({"library/announcements.json": document})
    assert refused.value.errors == ["library/announcements.json : document invalide : structure inattendue"]
    assert "AttributeError" in caplog.text


def test_a_write_the_database_refuses_is_reported_without_its_statement(single_names, monkeypatch, caplog):
    def refused_flush(self, objects=None):
        raise RuntimeError("INSERT INTO settings refusé")

    document = _export()["settings.json"]
    monkeypatch.setattr("sqlalchemy.orm.Session.flush", refused_flush)
    with caplog.at_level("WARNING", logger="app.config_apply.runner"), pytest.raises(ConfigErrors) as refused:
        _apply({"settings.json": document})
    assert refused.value.errors == ["settings.json : écriture refusée par la base"]
    assert "INSERT INTO settings refusé" in caplog.text
