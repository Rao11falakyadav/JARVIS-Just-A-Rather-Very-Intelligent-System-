"""JARVIS FastAPI application entrypoint."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    routes_auth,
    routes_chat,
    routes_health,
    routes_integrations,
    routes_memory,
    routes_monitoring,
    routes_settings,
    routes_tasks,
    routes_tools,
    routes_voice,
    routes_ws,
)
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.events import event_bus
from app.core.logging import setup_logging
from app.db.init_db import init_db
from app.db.session import get_session_factory
from app.llm.ollama_client import ollama_client
from app.monitoring.system import collect_system_snapshot
from app.monitoring.telemetry import record_metric_sample
from app.voice.stt import stt_service

logger = logging.getLogger("jarvis.main")


async def _telemetry_loop() -> None:
    """Periodically sample real system metrics and broadcast to connected WS clients."""
    while True:
        try:
            ollama = await ollama_client.get_status(timeout=1.5)
            loaded = ollama["loaded_models"][0]["name"] if ollama.get("loaded_models") else ""
            db = get_session_factory()()
            try:
                record_metric_sample(db, ollama_online=bool(ollama.get("online")), ollama_loaded_model=loaded)
            finally:
                db.close()
            stt_service.maybe_unload_idle()
            if event_bus.client_count > 0:
                await event_bus.publish(
                    "system.metrics",
                    {
                        "system": collect_system_snapshot(),
                        "ollama_online": ollama.get("online", False),
                        "loaded_models": ollama.get("loaded_models", []),
                    },
                )
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.debug("Telemetry sample skipped: %s", exc)
        await asyncio.sleep(15)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    setup_logging(level=settings.jarvis_log_level, json_format=settings.jarvis_log_json)
    init_db()
    logger.info(
        "JARVIS backend started (env=%s, model=%s, db=%s)",
        settings.jarvis_env,
        settings.jarvis_ollama_model,
        "postgresql" if "postgres" in settings.jarvis_database_url else "sqlite",
        extra={"event": "startup"},
    )
    task = asyncio.create_task(_telemetry_loop()) if settings.jarvis_env != "test" else None
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await ollama_client.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="JARVIS API",
        description="Local-first, autonomous, multimodal AI operating system backend.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    for router in [
        routes_health.router,
        routes_auth.router,
        routes_chat.router,
        routes_tasks.router,
        routes_tools.router,
        routes_memory.router,
        routes_voice.router,
        routes_integrations.router,
        routes_monitoring.router,
        routes_settings.router,
        routes_ws.router,
    ]:
        app.include_router(router)
    return app


app = create_app()
