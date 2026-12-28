"""Environment-aware settings view and safe runtime toggles."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.config import get_settings
from app.core.security import Role
from app.db.models import AuditLog, User
from app.db.session import get_db
from app.llm.ollama_client import ollama_client
from app.schemas.api import SettingsUpdateRequest
from app.tools.registry import tool_registry

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_public_settings(_user: User = Depends(get_current_user)) -> dict:
    data = get_settings().public_summary()
    data["ollama_model"] = ollama_client.model
    return data


@router.patch("")
def update_runtime_settings(
    body: SettingsUpdateRequest,
    admin: User = Depends(require_role(Role.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    changes: dict = {}
    if body.ollama_model is not None and body.ollama_model.strip():
        ollama_client.active_model_override = body.ollama_model.strip()
        changes["ollama_model"] = ollama_client.active_model_override
    if body.ollama_num_ctx is not None:
        settings.jarvis_ollama_num_ctx = body.ollama_num_ctx
        changes["ollama_num_ctx"] = body.ollama_num_ctx
    if body.auto_memory_enabled is not None:
        settings.jarvis_auto_memory_enabled = body.auto_memory_enabled
        changes["auto_memory_enabled"] = body.auto_memory_enabled
    if body.enable_browser_automation is not None:
        settings.jarvis_enable_browser_automation = body.enable_browser_automation
        changes["enable_browser_automation"] = body.enable_browser_automation
    if body.enable_desktop_automation is not None:
        settings.jarvis_enable_desktop_automation = body.enable_desktop_automation
        changes["enable_desktop_automation"] = body.enable_desktop_automation
        tool_registry.refresh_defaults()

    db.add(
        AuditLog(
            actor=admin.username,
            actor_role=admin.role,
            action="settings.updated",
            resource_type="settings",
            status="ok",
            details_json=changes,
        )
    )
    db.commit()
    summary = settings.public_summary()
    summary["ollama_model"] = ollama_client.model
    return summary
