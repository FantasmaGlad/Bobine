from pathlib import Path

from app.utils.deployment_profiles import macos


def _installation(tmp_path):
    agent = tmp_path / "LaunchAgents" / "com.bobine.app.plist"
    agent.parent.mkdir()
    agent.write_text("<plist/>")
    app = tmp_path / "Bobine.app"
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "MacOS" / "BobineBackend").write_text("binaire")
    return agent, app


def test_uninstall_removes_the_launch_agent_and_the_bundle(tmp_path):
    agent, app = _installation(tmp_path)
    assert macos.remove_installation(agent, app) is True
    assert not agent.exists() and not app.exists()


def test_uninstall_accepts_an_installation_already_partly_removed(tmp_path):
    assert macos.remove_installation(tmp_path / "absent.plist", tmp_path / "Absent.app") is True


def test_uninstall_stops_and_reports_when_the_bundle_cannot_be_removed(tmp_path, monkeypatch, caplog):
    agent, app = _installation(tmp_path)

    def refuse(path):
        raise PermissionError(13, "Operation not permitted", str(path))

    monkeypatch.setattr(macos.shutil, "rmtree", refuse)
    with caplog.at_level("ERROR"):
        assert macos.remove_installation(agent, app) is False
    assert app.exists() and "incomplète" in caplog.text


def test_the_handler_targets_the_user_launch_agent_then_exits(monkeypatch, tmp_path):
    removed, exits = [], []
    monkeypatch.setattr(macos.Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(macos, "remove_installation", lambda agent, app: removed.append((agent, app)))
    monkeypatch.setattr(macos.os, "_exit", exits.append)
    macos.MacOSHandler().start_uninstall()
    assert removed == [(tmp_path / "Library" / "LaunchAgents" / "com.bobine.app.plist", Path("/Applications/Bobine.app"))]
    assert exits == [0]
