"""Modular enterprise integration routes (list, real health checks, toggle, allowlisted REST call)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.errors import NotFoundError, PermissionDeniedError
from app.core.security import Role
from app.db.models import AuditLog, IntegrationConfig, User
from app.db.session import get_db
from app.integrations.connectors import RestApiConnector
from app.integrations.registry import integration_registry
from app.schemas.api import IntegrationUpdateRequest, RestConnectorRequest

router = APIRouter(prefix="/api/integrations", tags=["integrations"])


@router.get("")
def list_integrations(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = {r.name: r for r in db.scalars(select(IntegrationConfig)).all()}
    result: list[dict] = []
    for connector in integration_registry.list_all():
        meta = connector.describe()
        row = rows.get(connector.name)
        result.append(
            {
                **meta,
                "enabled": row.enabled if row else False,
                "config": row.config_json if row else {},
                "last_check_status": row.last_check_status if row else ("configured" if meta["configured"] else "unconfigured"),
                "last_check_at": row.last_check_at.isoformat() if (row and row.last_check_at) else None,
                "last_check_message": row.last_check_message if row else "",
            }
        )
    return result


@router.post("/{name}/check")
async def check_integration(
    name: str,
    user: User = Depends(require_role(Role.OPERATOR)),
    db: Session = Depends(get_db),
) -> dict:
    connector = integration_registry.get(name)
    if connector is None:
        raise NotFoundError(f"Integration '{name}' not found.")
    probe = await connector.health_check()
    row = db.scalar(select(IntegrationConfig).where(IntegrationConfig.name == name))
    if row is not None:
        row.last_check_status = probe.get("status", "unknown")
        row.last_check_message = probe.get("message", "")
        row.last_check_at = datetime.now(timezone.utc)
        db.add(
            AuditLog(
                actor=user.username,
                actor_role=user.role,
                action=f"integration.check.{name}",
                resource_type="integration",
                resource_id=name,
                status=row.last_check_status,
            )
        )
        db.commit()
    return {"name": name, **probe}


@router.put("/{name}")
def update_integration(
    name: str,
    body: IntegrationUpdateRequest,
    admin: User = Depends(require_role(Role.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    connector = integration_registry.get(name)
    if connector is None:
        raise NotFoundError(f"Integration '{name}' not found.")
    row = db.scalar(select(IntegrationConfig).where(IntegrationConfig.name == name))
    if row is None:
        raise NotFoundError(f"Integration config '{name}' not found.")
    # Prevent storing raw secrets inside DB config_json
    forbidden_keys = {"token", "secret", "password", "api_key", "refresh_token", "client_secret"}
    sanitized_cfg = {k: v for k, v in body.config.items() if k.lower() not in forbidden_keys}
    row.enabled = body.enabled
    row.config_json = sanitized_cfg
    db.add(
        AuditLog(
            actor=admin.username,
            actor_role=admin.role,
            action=f"integration.update.{name}",
            resource_type="integration",
            resource_id=name,
            status="ok",
            details_json={"enabled": body.enabled},
        )
    )
    db.commit()
    return {"name": name, "enabled": row.enabled, "config": row.config_json}


@router.post("/rest/request")
async def rest_request(
    body: RestConnectorRequest,
    admin: User = Depends(require_role(Role.ADMIN)),
) -> dict:
    if body.method.upper() != "GET":
        raise PermissionDeniedError("Direct mutating REST calls require the approval-gated agent workflow.")
    connector = integration_registry.get("rest_api")
    assert isinstance(connector, RestApiConnector)
    return await connector.request(body.method, body.url, params=body.params, body=body.body)
