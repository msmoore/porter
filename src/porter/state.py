from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field, replace
from typing import Iterable, Literal

Status = Literal["ok", "idle", "error", "off"]

STATUS_DOT_CLASS: dict[Status, str] = {
    "ok": "",
    "idle": "dot--idle",
    "error": "dot--error",
    "off": "dot--off",
}
STATUS_LABEL: dict[Status, str] = {
    "ok": "running",
    "idle": "idle",
    "error": "error",
    "off": "offline",
}


@dataclass
class ServiceState:
    port: int
    name: str
    kind: str
    description: str = ""
    stack: str = ""
    status: Status = "off"
    status_override: Status | None = None
    first_seen: float | None = None
    last_seen: float | None = None
    last_off_at: float | None = None

    def effective_status(self) -> Status:
        return self.status_override or self.status


@dataclass
class Snapshot:
    host: str
    process_start: float
    last_check: float
    poll_interval: float = 5.0
    services: list[ServiceState] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        c = {"total": len(self.services), "ok": 0, "idle": 0, "error": 0, "off": 0}
        for s in self.services:
            c[s.effective_status()] += 1
        return c


class StateStore:
    """Thread/async-safe holder for the current snapshot."""

    def __init__(self, host: str) -> None:
        self._lock = threading.Lock()
        self._snapshot = Snapshot(
            host=host, process_start=time.time(), last_check=time.time(), services=[]
        )

    def snapshot(self) -> Snapshot:
        with self._lock:
            return replace(
                self._snapshot,
                services=[replace(s) for s in self._snapshot.services],
            )

    def replace_services(
        self, services: Iterable[ServiceState], poll_interval: float | None = None
    ) -> None:
        with self._lock:
            existing = {s.port: s for s in self._snapshot.services}
            self._snapshot.services = [
                replace(
                    s,
                    first_seen=existing[s.port].first_seen
                    if s.port in existing
                    else s.first_seen,
                    last_seen=existing[s.port].last_seen
                    if s.port in existing
                    else s.last_seen,
                    last_off_at=existing[s.port].last_off_at
                    if s.port in existing
                    else s.last_off_at,
                    status=existing[s.port].status if s.port in existing else s.status,
                )
                for s in services
            ]
            if poll_interval is not None:
                self._snapshot.poll_interval = poll_interval

    def remove_service(self, port: int) -> bool:
        with self._lock:
            before = len(self._snapshot.services)
            self._snapshot.services = [
                s for s in self._snapshot.services if s.port != port
            ]
            return len(self._snapshot.services) < before

    def update_metadata(self, port: int, **fields) -> ServiceState | None:
        with self._lock:
            for i, s in enumerate(self._snapshot.services):
                if s.port != port:
                    continue
                updated = replace(
                    s, **{k: v for k, v in fields.items() if hasattr(s, k)}
                )
                self._snapshot.services[i] = updated
                return updated
            return None

    def update_probe(self, port: int, reachable: bool, now: float) -> None:
        with self._lock:
            for s in self._snapshot.services:
                if s.port != port:
                    continue
                if reachable:
                    if s.status != "ok":
                        s.first_seen = now
                    s.last_seen = now
                    s.status = "ok"
                else:
                    if s.status == "ok":
                        s.last_off_at = now
                    s.status = "off"
                break
            self._snapshot.last_check = now
