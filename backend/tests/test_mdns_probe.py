import socket
import sys
import threading
import types

from app.devices import locality
from app.utils import mdns


class Record:
    def __init__(self, ip):
        self.address = socket.inet_aton(ip)


class FakeZeroconf:
    def __init__(self, answers):
        self.answers = answers
        self.sent = []
        self.cache = self

    def send(self, out):
        self.sent.append(out)

    def get_all_by_details(self, name, record_type, record_class):
        return [Record(ip) for ip in self.answers.get(name, [])]


def android_zeroconf(monkeypatch):
    """zeroconf 0.39 : questions et cache, sans AddressResolverIPv4."""
    module = types.ModuleType("zeroconf")
    module.const = types.SimpleNamespace(_FLAGS_QR_QUERY=0, _TYPE_A=1, _CLASS_IN=1)

    class DNSOutgoing:
        def __init__(self, flags):
            self.questions = []

        def add_question(self, question):
            self.questions.append(question)

    module.DNSOutgoing = DNSOutgoing
    module.DNSQuestion = lambda name, record_type, record_class: name
    monkeypatch.setitem(sys.modules, "zeroconf", module)
    monkeypatch.setattr(mdns, "_PROBE_TIMEOUT_MS", 300)
    monkeypatch.setattr(mdns, "_stop_event", threading.Event())
    monkeypatch.setattr(locality, "own_ip_addresses", lambda: {"10.0.0.5"})


def test_the_fallback_probe_sees_a_name_held_by_another_device(monkeypatch):
    android_zeroconf(monkeypatch)
    zc = FakeZeroconf({"bobine.local.": ["10.0.0.9"]})
    assert mdns._held_by_other(zc, "bobine", "10.0.0.5") is True
    assert zc.sent and zc.sent[0].questions == ["bobine.local."]


def test_the_fallback_probe_ignores_our_own_answer_and_free_names(monkeypatch):
    android_zeroconf(monkeypatch)
    zc = FakeZeroconf({"bobine.local.": ["10.0.0.5"]})
    assert mdns._held_by_other(zc, "bobine", "10.0.0.5") is False
    assert mdns._held_by_other(zc, "bobine-2", "10.0.0.5") is False


def test_the_second_device_publishes_the_next_name(monkeypatch):
    android_zeroconf(monkeypatch)
    zc = FakeZeroconf({"bobine.local.": ["10.0.0.9"]})
    assert mdns._free_hostname(zc, "10.0.0.5") == "bobine-2"


def test_a_failing_probe_is_logged_and_treated_as_free(monkeypatch, caplog):
    android_zeroconf(monkeypatch)
    zc = FakeZeroconf({})
    zc.send = lambda out: (_ for _ in ()).throw(OSError("réseau absent"))
    assert mdns._held_by_other(zc, "bobine", "10.0.0.5") is False
    assert "Sonde mDNS de bobine.local en échec" in caplog.text
