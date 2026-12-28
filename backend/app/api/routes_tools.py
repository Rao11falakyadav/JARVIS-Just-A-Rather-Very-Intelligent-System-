"""Tool registry inspection, MCP schema export, and controlled direct invocation."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.security import Role
from app.db.models import ToolExecutionLog, User
from app.db.session import get_db
from app.schemas.api import DirectToolInvokeRequest
from app.tools.registry import tool_registry

router = APIRouter(prefix="/api/tools", tags=["tools"])


@router.get("")
def list_tools(_user: User = Depends(get_current_user)) -> dict:
    return {"tools": tool_registry.list_tools()}


@router.get("/mcp-schema")
def mcp_schema(_user: User = Depends(get_current_user)) -> dict:
    return {"protocol": "mcp-jsonrpc-2.0", "tools": tool_registry.export_mcp_tools()}


@router.get("/logs")
def tool_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    logs = list(
        db.scalars(select(ToolExecutionLog).order_by(desc(ToolExecutionLog.id)).limit(limit)).all()
    )
    return [
        {
            "id": l.id,
            "task_id": l.task_id,
            "actor": l.actor,
            "tool_name": l.tool_name,
            "arguments_json": l.arguments_json,
            "risk_level": l.risk_level,
            "permission_outcome": l.permission_outcome,
            "executed": l.executed,
            "success": l.success,
            "latency_ms": l.latency_ms,
            "error_message": l.error_message,
            "output_summary": l.output_summary,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


@router.post("/invoke")
async def invoke_tool(
    body: DirectToolInvokeRequest,
    user: User = Depends(require_role(Role.OPERATOR)),
    db: Session = Depends(get_db),
) -> dict:
    # Direct invocation never bypasses approval requirements for restricted tools.
    decision, res, latency_ms = await tool_registry.execute_with_audit(
        db,
        tool_name=body.tool_name,
        arguments=body.arguments,
        actor=user.username,
        actor_role=user.role,
        user_id=user.id,
        approved=False,
    )
    return {
        "tool_name": body.tool_name,
        "permission_decision": decision,
        "latency_ms": latency_ms,
        "result": res.model_dump(mode="json"),
    }
