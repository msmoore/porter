from __future__ import annotations

import asyncio
from dataclasses import dataclass

from porter.state import ServiceState


@dataclass(frozen=True)
class PortHint:
    name: str
    kind: str
    description: str
    stack: str


PORT_HINTS: dict[int, PortHint] = {
    3000: PortHint("Node dev server", "web", "Common Node/React dev server.", "node"),
    3001: PortHint("Node dev server", "web", "Common Node/React dev server.", "node"),
    4321: PortHint("Astro", "web", "Astro dev server with hot reload.", "astro · node"),
    5000: PortHint(
        "Flask / dev", "web", "Flask or generic Python dev server.", "python"
    ),
    5173: PortHint("Vite", "web", "Vite playground.", "vite"),
    5432: PortHint("Postgres", "datastore", "PostgreSQL database server.", "postgres"),
    6006: PortHint(
        "TensorBoard", "research", "TensorBoard run visualizer.", "tensorboard"
    ),
    6379: PortHint("Redis", "datastore", "Redis in-memory store.", "redis"),
    7860: PortHint("Gradio", "research", "Gradio app.", "gradio"),
    8000: PortHint(
        "FastAPI / Django", "api", "Common Python web framework default.", "python"
    ),
    8080: PortHint("Web / API", "web", "Generic local web service.", ""),
    8888: PortHint("Jupyter", "research", "Jupyter notebook server.", "python"),
    9000: PortHint("Tool", "tool", "Local tool.", ""),
    9009: PortHint("Storybook", "tool", "Component explorer.", "storybook"),
    9090: PortHint("Prometheus", "tool", "Prometheus metrics server.", "prometheus"),
    11434: PortHint("Ollama", "model", "Local model host.", "ollama"),
    27017: PortHint("MongoDB", "datastore", "MongoDB database server.", "mongodb"),
}


async def tcp_probe(port: int, timeout: float) -> bool:
    """Try to open a TCP connection to localhost:port. Returns True if reachable."""
    try:
        _reader, writer = await asyncio.wait_for(
            asyncio.open_connection("127.0.0.1", port), timeout=timeout
        )
    except (OSError, asyncio.TimeoutError):
        return False
    writer.close()
    try:
        await writer.wait_closed()
    except OSError:
        pass
    return True


async def discover(
    timeout: float = 0.25, exclude_ports: set[int] | None = None
) -> list[ServiceState]:
    """Scan curated ports concurrently. Returns ServiceState entries for those that responded."""
    exclude = exclude_ports or set()
    ports = [p for p in PORT_HINTS if p not in exclude]
    reachable = await asyncio.gather(*(tcp_probe(p, timeout) for p in ports))
    found = [
        ServiceState(
            port=port,
            name=PORT_HINTS[port].name,
            kind=PORT_HINTS[port].kind,
            description=PORT_HINTS[port].description,
            stack=PORT_HINTS[port].stack,
        )
        for port, ok in zip(ports, reachable)
        if ok
    ]
    found.sort(key=lambda s: s.port)
    return found


def discover_sync(
    timeout: float = 0.25, exclude_ports: set[int] | None = None
) -> list[ServiceState]:
    return asyncio.run(discover(timeout=timeout, exclude_ports=exclude_ports))
