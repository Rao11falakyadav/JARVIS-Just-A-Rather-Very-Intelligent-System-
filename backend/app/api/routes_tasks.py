"""Autonomous agent task lifecycle and human approval routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.agent.runner import (
    create_task_record,
    resume_task_after_approval,
    run_task_pipeline,
    serialize_task,
)
from app.api.deps import get_current_user, require_role
from app.core.errors import NotFoundError, ValidationError
from app.core.security import Role
from app.db.models import ApprovalRequest, Task, User
from app.db.session import get_db
from app.schemas.api import ApprovalDecisionRequest, TaskCreateRequest

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("")
def list_tasks(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(Task).order_by(desc(Task.created_at)).limit(limit)
    if status:
        stmt = stmt.where(Task.status == status.upper())
    tasks = list(db.scalars(stmt).all())
    return [serialize_task(t) for t in tasks]


@router.get("/approvals/pending")
def list_pending_approvals(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    approvals = list(
        db.scalars(
            select(ApprovalRequest)
            .where(ApprovalRequest.status == "PENDING")
            .order_by(desc(ApprovalRequest.created_at))
        ).all()
    )
    return [
        {
            "id": a.id,
            "task_id": a.task_id,
            "step_id": a.step_id,
            "tool_name": a.tool_name,
            "risk_level": a.risk_level,
            "reason": a.reason,
            "arguments_json": a.arguments_json,
            "preview_text": a.preview_text,
            "status": a.status,
            "requested_by": a.requested_by,
            "created_at": a.created_at.isoformat(),
        }
        for a in approvals
    ]


@router.get("/{task_id}")
def get_task(
    task_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("Task not found.")
    return serialize_task(task)


@router.post("")
async def create_and_run_task(
    body: TaskCreateRequest,
    user: User = Depends(require_role(Role.OPERATOR)),
    db: Session = Depends(get_db),
) -> dict:
    task = create_task_record(
        db,
        user_id=user.id,
        user_request=body.request.strip(),
        conversation_id=body.conversation_id,
        project_scope=body.project_scope,
    )
    return await run_task_pipeline(task.id, actor=user.username, actor_role=user.role, user_id=user.id)


@router.post("/approvals/{approval_id}/decide")
async def decide_approval(
    approval_id: int,
    body: ApprovalDecisionRequest,
    admin: User = Depends(require_role(Role.ADMIN)),
) -> dict:
    try:
        return await resume_task_after_approval(
            approval_id,
            decision=body.decision,
            decided_by=admin.username,
            decider_role=admin.role,
            note=body.note,
        )
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
