from porter.state import ServiceState, StateStore


def test_replace_services_carries_status_and_timestamps_across_reload():
    """A config reload (with same port but different metadata) must preserve the
    live status + first_seen/last_seen — otherwise the dot would flicker every tick."""
    store = StateStore(host="test")
    store.replace_services([ServiceState(port=3000, name="A", kind="web")])
    store.update_probe(3000, reachable=True, now=100.0)

    store.replace_services(
        [ServiceState(port=3000, name="A renamed", kind="research", description="d")]
    )
    s = store.snapshot().services[0]
    assert s.name == "A renamed"
    assert s.kind == "research"
    assert s.description == "d"
    assert s.status == "ok"
    assert s.first_seen == 100.0
    assert s.last_seen == 100.0


def test_replace_services_initial_off():
    store = StateStore(host="test")
    store.replace_services([ServiceState(port=4000, name="B", kind="api")])
    s = store.snapshot().services[0]
    assert s.status == "off"
    assert s.first_seen is None


def test_update_probe_transitions():
    store = StateStore(host="test")
    store.replace_services([ServiceState(port=3000, name="A", kind="web")])

    store.update_probe(3000, reachable=True, now=100.0)
    s = store.snapshot().services[0]
    assert s.status == "ok"
    assert s.first_seen == 100.0
    assert s.last_seen == 100.0

    store.update_probe(3000, reachable=True, now=150.0)
    s = store.snapshot().services[0]
    assert s.first_seen == 100.0  # not reset while still ok
    assert s.last_seen == 150.0

    store.update_probe(3000, reachable=False, now=200.0)
    s = store.snapshot().services[0]
    assert s.status == "off"
    assert s.last_off_at == 200.0

    store.update_probe(3000, reachable=True, now=300.0)
    s = store.snapshot().services[0]
    assert s.status == "ok"
    assert s.first_seen == 300.0  # reset on transition back to ok


def test_remove_service():
    store = StateStore(host="test")
    store.replace_services(
        [
            ServiceState(port=3000, name="A", kind="web"),
            ServiceState(port=4000, name="B", kind="api"),
        ]
    )
    assert store.remove_service(3000) is True
    assert [s.port for s in store.snapshot().services] == [4000]
    assert store.remove_service(9999) is False


def test_update_metadata():
    store = StateStore(host="test")
    store.replace_services([ServiceState(port=3000, name="A", kind="web")])
    updated = store.update_metadata(3000, name="A renamed", description="d")
    assert updated is not None
    assert updated.name == "A renamed"
    assert updated.description == "d"
    assert store.snapshot().services[0].name == "A renamed"
    assert store.update_metadata(9999, name="x") is None


def test_snapshot_is_isolated_from_mutation():
    store = StateStore(host="test")
    store.replace_services([ServiceState(port=3000, name="A", kind="web")])
    snap = store.snapshot()
    snap.services[0].name = "mutated"
    assert store.snapshot().services[0].name == "A"


def test_replace_services_carries_poll_interval():
    store = StateStore(host="test")
    store.replace_services([], poll_interval=7.5)
    assert store.snapshot().poll_interval == 7.5


def test_status_override_takes_precedence():
    s = ServiceState(
        port=3000, name="A", kind="web", status="ok", status_override="idle"
    )
    assert s.effective_status() == "idle"


def test_counts():
    store = StateStore(host="test")
    store.replace_services(
        [
            ServiceState(port=1, name="a", kind="web"),
            ServiceState(port=2, name="b", kind="web"),
            ServiceState(port=3, name="c", kind="web"),
        ]
    )
    store.update_probe(1, reachable=True, now=100.0)
    store.update_probe(2, reachable=True, now=100.0)
    counts = store.snapshot().counts()
    assert counts == {"total": 3, "ok": 2, "idle": 0, "error": 0, "off": 1}
