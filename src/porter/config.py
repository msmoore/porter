from __future__ import annotations

import os
import socket
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import tomli_w

from porter.state import ServiceState

CONFIG_DIR = Path(
    os.environ.get("PORTER_CONFIG_DIR", Path.home() / ".config" / "porter")
)
CONFIG_PATH = CONFIG_DIR / "services.toml"

VALID_KINDS = {"web", "research", "model", "api", "datastore", "tool"}


@dataclass
class Config:
    host: str = field(default_factory=socket.gethostname)
    porter_port: int = 7777
    poll_interval: float = 5.0
    probe_timeout: float = 0.5
    discovery_interval: float = 60.0
    services: list[ServiceState] = field(default_factory=list)


def load(path: Path = CONFIG_PATH) -> Config:
    if not path.exists():
        return Config()
    with path.open("rb") as f:
        data = tomllib.load(f)
    services: list[ServiceState] = []
    for entry in data.get("service", []):
        kind = entry.get("kind", "tool")
        if kind not in VALID_KINDS:
            print(
                f"porter: ignoring service on port {entry.get('port')!r}: unknown kind {kind!r}",
                file=sys.stderr,
            )
            continue
        services.append(
            ServiceState(
                port=int(entry["port"]),
                name=str(entry.get("name", f"localhost:{entry['port']}")),
                kind=kind,
                description=str(entry.get("description", "")),
                stack=str(entry.get("stack", "")),
                status_override=entry.get("status_override"),
            )
        )
    return Config(
        host=str(data.get("host", socket.gethostname())),
        porter_port=int(data.get("porter_port", 7777)),
        poll_interval=float(data.get("poll_interval", 5.0)),
        probe_timeout=float(data.get("probe_timeout", 0.5)),
        discovery_interval=float(data.get("discovery_interval", 60.0)),
        services=services,
    )


def delete_service(port: int, *, path: Path = CONFIG_PATH) -> bool:
    """Remove the service with the given port from disk. Returns True if removed."""
    config = load(path)
    before = len(config.services)
    config.services = [s for s in config.services if s.port != port]
    if len(config.services) < before:
        save(config, path)
        return True
    return False


def update_service(port: int, *, path: Path = CONFIG_PATH, **fields) -> bool:
    """Update fields on the service with the given port and persist to disk.
    Returns True if the service was found and saved, False otherwise.
    """
    config = load(path)
    for s in config.services:
        if s.port != port:
            continue
        for k, v in fields.items():
            if hasattr(s, k):
                setattr(s, k, v)
        save(config, path)
        return True
    return False


def save(config: Config, path: Path = CONFIG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict = {
        "host": config.host,
        "porter_port": config.porter_port,
        "poll_interval": config.poll_interval,
        "probe_timeout": config.probe_timeout,
        "discovery_interval": config.discovery_interval,
        "service": [
            {
                "port": s.port,
                "name": s.name,
                "kind": s.kind,
                "description": s.description,
                "stack": s.stack,
                **({"status_override": s.status_override} if s.status_override else {}),
            }
            for s in config.services
        ],
    }
    with path.open("wb") as f:
        tomli_w.dump(payload, f)
