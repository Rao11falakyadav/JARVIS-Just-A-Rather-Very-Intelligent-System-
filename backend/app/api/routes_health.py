"""Public liveness check and authenticated full system readiness report."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.events import event_bus
from app.db.models import User
from app.db.session import get_db
from app.llm.ollama_client import ollama_client
from app.monitoring.system import collect_system_snapshot
from app.voice.stt import stt_service
from app.voice.tts import tts_service

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
async def liveness() -> dict:
    """Lightweight unauthenticated liveness endpoint for Docker/load balancers."""
    return {
        "status": "ok",
        "service": "jarvis-backend",
        "version": "0.1.0",
        "auth_required": True,
    }


@router.get("/status")
async def readiness_status(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    ollama = await ollama_client.get_status(timeout=2.5)
    sys_snap = collect_system_snapshot()
    return {
        "status": "ok" if db_ok else "degraded",
        "env": settings.jarvis_env,
        "database": {
            "ok": db_ok,
            "dialect": "postgresql" if "postgres" in settings.jarvis_database_url else "sqlite",
        },
        "ollama": ollama,
        "voice": {
            "stt": stt_service.status(),
            "tts": tts_service.status(),
        },
        "websocket_clients": event_bus.client_count,
        "system": sys_snap,
    }
