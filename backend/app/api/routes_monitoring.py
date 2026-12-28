"""System monitoring, telemetry, audit log, and agent evaluation routes."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.agent.evaluator import run_eval_suite
from app.api.deps import get_current_user, require_role
from app.core.security import Role
from app.db.models import AuditLog, User
from app.db.session import get_db, get_session_factory
from app.llm.ollama_client import ollama_client
from app.monitoring.system import collect_system_snapshot
from app.monitoring.telemetry import get_agent_stats

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])


def _load_agent_stats() -> dict:
    # Create a thread-local SQLAlchemy session so sessions are never shared across threads.
    session = get_session_factory()()
    try:
        return get_agent_stats(session)
    finally:
        session.close()


@router.get("/overview")
async def monitoring_overview(
    _user: User = Depends(get_current_user),
) -> dict:
    sys_snap = collect_system_snapshot()
    ollama = await ollama_client.get_status(timeout=2.5)
    stats = await asyncio.to_thread(_load_agent_stats)
    return {
        "system": sys_snap,
        "ollama": ollama,
        "llm": ollama_client.metrics(),
        "agent": stats,
    }


@router.get("/audits")
def list_audits(
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_role(Role.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = list(db.scalars(select(AuditLog).order_by(desc(AuditLog.id)).limit(limit)).all())
    return [
        {
            "id": a.id,
            "actor": a.actor,
            "actor_role": a.actor_role,
            "action": a.action,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "status": a.status,
            "details": a.details_json,
            "ip_address": a.ip_address,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.post("/evals/run")
def trigger_evals(
    admin: User = Depends(require_role(Role.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    res = run_eval_suite(db)
    db.add(
        AuditLog(
            actor=admin.username,
            actor_role=admin.role,
            action="evals.run",
            resource_type="eval_run",
            resource_id=str(res.get("id", "")),
            status="ok",
            details_json={"pass_rate": res["pass_rate"], "passed": res["passed_cases"], "total": res["total_cases"]},
        )
    )
    db.commit()
    return res
