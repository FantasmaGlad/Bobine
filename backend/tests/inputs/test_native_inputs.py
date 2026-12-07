import asyncio
import json
import sys
import threading
import types

from app.inputs import native, native_watch
from app.inputs.bindings import DEFAULT_BINDINGS
from app.events.ws_manager import ConnectionManager


def test_every_remote_key_has_a_default_binding():
    for code, name in native.REMOTE_KEYS.items():
        assert f"key:{name}" in DEFAULT_BINDINGS, (code, name)


def test_codes_become_the_sources_the_browser_uses():
    assert native.source_for("remote", 164) == "key:MediaPlayPause"
    assert native.source_for("gamepad", 0x130) == "pad:0"
    assert native.source_for("gamepad", 0x220) == "pad:12"
    assert native.source_for("gamepad", 164) is None
    assert native.source_for("remote", 9999) is None


def test_only_well_formed_lines_become_messages():
    line = json.dumps({"support": "remote", "device": "R", "code": 164, "state": "press"})
    assert native.message_for(line) == {"event": "native_input", "source": "key:MediaPlayPause", "state": "press"}
    assert native.message_for(line.replace("press", "release"))["state"] == "release"
    for bad in ("not json", "[]", json.dumps({"support": "remote", "code": True, "state": "press"}),
                json.dumps({"support": "remote", "code": 164, "state": "held"}),
                json.dumps({"support": "remote", "code": 164, "state": "press", "pad": "x" * 2000})):
        assert native.message_for(bad) is None


def test_only_a_reported_failure_is_read_as_one():
    assert native.failure_for(json.dumps({"error": "/dev/input/event5: Permission denied"})) == \
        "/dev/input/event5: Permission denied"
    for other in ("not json", "[]", json.dumps({"error": ""}), json.dumps({"error": 3}),
                  json.dumps({"support": "remote", "code": 164, "state": "press"}),
                  json.dumps({"error": "x" * 2000})):
        assert native.failure_for(other) is None


def test_the_relay_logs_a_failure_the_component_reports(tmp_path, monkeypatch, caplog):
    script = tmp_path / "component.py"
    script.write_text(
        "import json, sys\n"
        "print(json.dumps({'error': '/dev/input/event5: Permission denied'}), flush=True)\n"
        "print(json.dumps({'support': 'gamepad', 'device': 'P', 'code': 304, 'state': 'press'}), flush=True)\n"
        "sys.stdin.read()\n"
    )
    monkeypatch.setattr(native_watch, "find_binary", lambda profile: [sys.executable, str(script)])
    received, arrived = [], threading.Event()

    def send(message):
        received.append(message)
        arrived.set()

    with caplog.at_level("WARNING", logger=native_watch.logger.name):
        assert native_watch.start("linux-desktop", send) is True
        assert arrived.wait(5)
        native_watch.stop()
    assert received == [{"event": "native_input", "source": "pad:0", "state": "press"}]
    assert [record.getMessage() for record in caplog.records] == \
        ["Lecture native des entrées : '/dev/input/event5: Permission denied'"]


def test_the_relay_forwards_component_lines_and_stops(tmp_path, monkeypatch):
    script = tmp_path / "component.py"
    script.write_text(
        "import json, sys\n"
        "print(json.dumps({'support': 'gamepad', 'device': 'P', 'code': 304, 'state': 'press'}), flush=True)\n"
        "print('garbage', flush=True)\n"
        "sys.stdin.read()\n"
    )
    monkeypatch.setattr(native_watch, "find_binary", lambda profile: [sys.executable, str(script)])
    received, arrived = [], threading.Event()

    def send(message):
        received.append(message)
        arrived.set()

    assert native_watch.start("linux-desktop", send) is True
    assert native_watch.start("linux-desktop", send) is False
    assert arrived.wait(5)
    native_watch.stop()
    assert received == [{"event": "native_input", "source": "pad:0", "state": "press"}]
    assert native_watch._process is None


def test_without_the_component_the_browser_stays_alone(monkeypatch):
    monkeypatch.setattr(native_watch, "find_binary", lambda profile: None)
    assert native_watch.start("android", lambda message: None) is False


class FakeSocket:
    def __init__(self, host):
        self.client = types.SimpleNamespace(host=host)
        self.sent = []

    async def send_text(self, text):
        self.sent.append(json.loads(text))


def test_native_inputs_reach_only_the_screens_of_this_machine():
    manager = ConnectionManager()
    local, loopback6, remote = FakeSocket("127.0.0.1"), FakeSocket("::1"), FakeSocket("203.0.113.9")
    for socket in (local, loopback6, remote):
        manager.active_connections[socket] = None
    asyncio.run(manager.broadcast_local({"event": "native_input"}))
    assert local.sent and loopback6.sent and not remote.sent
