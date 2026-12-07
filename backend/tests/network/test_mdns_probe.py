import threading

import zeroconf

from app.devices import locality
from app.network import mdns


class FakeNetwork:
    def __init__(self, answers, failure=None):
        self.answers = answers
        self.failure = failure
        self.asked = []


def resolver_on(monkeypatch, network):
    class Resolver:
        def __init__(self, name):
            self.name = name

        def request(self, zc, timeout_ms):
            network.asked.append(self.name)
            if network.failure:
                raise network.failure
            return self.name in network.answers

        def parsed_addresses(self):
            return network.answers[self.name]

    monkeypatch.setattr(zeroconf, "AddressResolverIPv4", Resolver)
    monkeypatch.setattr(locality, "own_ip_addresses", lambda: {"10.0.0.5"})
    monkeypatch.setattr(mdns, "_stop_event", threading.Event())


def test_the_probe_sees_a_name_held_by_another_device(monkeypatch):
    network = FakeNetwork({"bobine.local.": ["10.0.0.9"]})
    resolver_on(monkeypatch, network)
    assert mdns._held_by_other(None, "bobine", "10.0.0.5") is True
    assert network.asked == ["bobine.local."]


def test_the_probe_ignores_our_own_answer_and_free_names(monkeypatch):
    resolver_on(monkeypatch, FakeNetwork({"bobine.local.": ["10.0.0.5"]}))
    assert mdns._held_by_other(None, "bobine", "10.0.0.5") is False
    assert mdns._held_by_other(None, "bobine-2", "10.0.0.5") is False


def test_the_second_device_publishes_the_next_name(monkeypatch):
    resolver_on(monkeypatch, FakeNetwork({"bobine.local.": ["10.0.0.9"]}))
    assert mdns._free_hostname(None, "10.0.0.5") == "bobine-2"


def test_a_failing_probe_is_logged_and_treated_as_free(monkeypatch, caplog):
    resolver_on(monkeypatch, FakeNetwork({}, failure=OSError("réseau absent")))
    assert mdns._held_by_other(None, "bobine", "10.0.0.5") is False
    assert "Sonde mDNS de bobine.local en échec" in caplog.text
