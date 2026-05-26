from porter import config as cfg
from porter.state import ServiceState


def test_roundtrip_preserves_all_fields(tmp_path):
    path = tmp_path / "services.toml"
    config = cfg.Config(
        host="testhost",
        porter_port=8888,
        poll_interval=2.5,
        probe_timeout=0.25,
        discovery_interval=30.0,
        services=[
            ServiceState(
                port=3000, name="A", kind="web", description="d", stack="node"
            ),
            ServiceState(
                port=5432, name="DB", kind="datastore", status_override="idle"
            ),
        ],
    )
    cfg.save(config, path=path)
    loaded = cfg.load(path=path)
    assert loaded.host == "testhost"
    assert loaded.porter_port == 8888
    assert loaded.poll_interval == 2.5
    assert loaded.probe_timeout == 0.25
    assert loaded.discovery_interval == 30.0
    assert len(loaded.services) == 2
    assert loaded.services[0].port == 3000
    assert loaded.services[0].description == "d"
    assert loaded.services[0].stack == "node"
    assert loaded.services[1].status_override == "idle"


def test_missing_file_returns_defaults(tmp_path):
    config = cfg.load(path=tmp_path / "absent.toml")
    assert config.services == []
    assert config.porter_port == 7777
    assert config.poll_interval == 5.0


def test_invalid_kind_is_skipped(tmp_path):
    path = tmp_path / "services.toml"
    path.write_text(
        "porter_port = 7777\n"
        '[[service]]\nport = 3000\nname = "good"\nkind = "web"\n'
        '[[service]]\nport = 4000\nname = "bad"\nkind = "bogus"\n'
    )
    config = cfg.load(path=path)
    assert [s.port for s in config.services] == [3000]


def test_update_service(tmp_path):
    path = tmp_path / "services.toml"
    cfg.save(
        cfg.Config(services=[ServiceState(port=3000, name="A", kind="web")]),
        path=path,
    )
    assert (
        cfg.update_service(3000, path=path, name="A renamed", description="new") is True
    )
    loaded = cfg.load(path=path)
    assert loaded.services[0].name == "A renamed"
    assert loaded.services[0].description == "new"
    assert cfg.update_service(9999, path=path, name="x") is False


def test_delete_service(tmp_path):
    path = tmp_path / "services.toml"
    cfg.save(
        cfg.Config(
            services=[
                ServiceState(port=3000, name="A", kind="web"),
                ServiceState(port=4000, name="B", kind="api"),
            ]
        ),
        path=path,
    )
    assert cfg.delete_service(3000, path=path) is True
    assert [s.port for s in cfg.load(path=path).services] == [4000]
    assert cfg.delete_service(9999, path=path) is False
