from __future__ import annotations

import asyncio
import time
import tomllib

from porter import config as cfg
from porter.discovery import discover, tcp_probe
from porter.state import StateStore


def _merge_new(existing: list, found: list) -> list:
    known = {s.port for s in existing}
    return sorted(
        existing + [s for s in found if s.port not in known], key=lambda s: s.port
    )


async def poll_once(store: StateStore, config: cfg.Config) -> None:
    now = time.time()
    results = await asyncio.gather(
        *(tcp_probe(s.port, config.probe_timeout) for s in config.services)
    )
    for service, reachable in zip(config.services, results):
        store.update_probe(service.port, reachable, now)


async def poll_forever(store: StateStore, porter_port: int) -> None:
    """Background loop: reload config each tick (so user edits take effect), then probe.

    Re-runs discovery every `discovery_interval` seconds, appending any newly
    listening ports from the curated set to the TOML.
    """
    last_discovery = float("-inf")  # forces a sweep on the first tick
    while True:
        try:
            config = cfg.load()
        except (OSError, tomllib.TOMLDecodeError) as exc:
            print(f"porter: failed to load config: {exc}")
            await asyncio.sleep(5.0)
            continue

        now = time.monotonic()
        if (now - last_discovery) >= config.discovery_interval:
            known_ports = {s.port for s in config.services}
            found = await discover(exclude_ports={porter_port, *known_ports})
            if found:
                config.services = _merge_new(config.services, found)
                cfg.save(config)
            last_discovery = now

        store.replace_services(config.services, poll_interval=config.poll_interval)
        await poll_once(store, config)
        await asyncio.sleep(config.poll_interval)
