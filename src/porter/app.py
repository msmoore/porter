from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, field_validator

from porter import config as cfg
from porter.poller import poll_forever
from porter.state import (
    STATUS_DOT_CLASS,
    STATUS_LABEL,
    ServiceState,
    Snapshot,
    StateStore,
)

PKG_DIR = Path(__file__).resolve().parent
STATIC_DIR = PKG_DIR / "static"
TEMPLATE_DIR = PKG_DIR / "templates"


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=400)
    kind: str | None = None
    stack: str | None = Field(default=None, max_length=80)

    @field_validator("kind")
    @classmethod
    def _kind_valid(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if v not in cfg.VALID_KINDS:
            raise ValueError(f"kind must be one of {sorted(cfg.VALID_KINDS)}")
        return v


def _format_uptime(seconds: int, prefix: str = "") -> str:
    seconds = max(0, seconds)
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days:
        return f"{prefix}{days}d {hours:02d}h"
    if hours:
        return f"{prefix}{hours}h {minutes:02d}m"
    return f"{prefix}{minutes}m"


def _uptime_text(state: ServiceState) -> str:
    if state.effective_status() != "ok" or state.first_seen is None:
        if state.last_off_at is not None:
            return time.strftime("offline %H:%M", time.localtime(state.last_off_at))
        return "offline"
    return _format_uptime(int(time.time() - state.first_seen), prefix="up ")


def _service_view(state: ServiceState) -> dict:
    s = state.effective_status()
    return {
        "port": state.port,
        "name": state.name,
        "kind": state.kind,
        "description": state.description,
        "stack": state.stack,
        "status": s,
        "status_label": STATUS_LABEL[s],
        "dot_class": STATUS_DOT_CLASS[s],
        "uptime_text": _uptime_text(state),
    }


def _snapshot_payload(snapshot: Snapshot) -> dict:
    return {
        "host": snapshot.host,
        "porter_uptime": _format_uptime(int(time.time() - snapshot.process_start)),
        "last_check": snapshot.last_check,
        "poll_interval": snapshot.poll_interval,
        "counts": snapshot.counts(),
        "services": [_service_view(s) for s in snapshot.services],
    }


def create_app(porter_port: int) -> FastAPI:
    config = cfg.load()
    store = StateStore(host=config.host)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        task = asyncio.create_task(poll_forever(store, porter_port))
        try:
            yield
        finally:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    app = FastAPI(lifespan=lifespan, title="Porter")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    templates = Jinja2Templates(directory=str(TEMPLATE_DIR))

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        payload = _snapshot_payload(store.snapshot())
        return templates.TemplateResponse(request, "index.html", payload)

    @app.delete("/api/services/{port}", status_code=204)
    async def delete_service(port: int) -> Response:
        if not cfg.delete_service(port):
            raise HTTPException(status_code=404, detail=f"no service on port {port}")
        store.remove_service(port)
        return Response(status_code=204)

    @app.patch("/api/services/{port}", response_class=JSONResponse)
    async def patch_service(port: int, body: ServiceUpdate) -> JSONResponse:
        fields = body.model_dump(exclude_none=True)
        if not fields:
            raise HTTPException(status_code=400, detail="no fields to update")
        if not cfg.update_service(port, **fields):
            raise HTTPException(status_code=404, detail=f"no service on port {port}")
        updated = store.update_metadata(port, **fields)
        if updated is None:
            raise HTTPException(
                status_code=404, detail=f"service on port {port} not in state"
            )
        return JSONResponse(_service_view(updated))

    @app.get("/api/services", response_class=JSONResponse)
    async def api_services() -> JSONResponse:
        return JSONResponse(_snapshot_payload(store.snapshot()))

    return app
