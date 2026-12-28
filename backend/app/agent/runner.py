"""Task execution runner managing persistence, WebSocket broadcasts, approvals, and resumes."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.graph import jarvis_graph
from app.agent.state import AgentState
from app.core.config import get_settings
from app.core.events import event_bus
from app.db.models import ApprovalRequest, AuditLog, Message, Task, TaskStep
from app.db.session import get_session_factory

logger = logging.getLogger("jarvis.agent.runner")

# In-memory checkpoint state for tasks paused awaiting human approval
_PAUSED_STATES: dict[str, AgentState] = {}


def serialize_task(task: Task) -> dict[str, Any]:
    return {
        "id": task.id,
        "conversation_id": task.conversation_id,
        "user_request": task.user_request,
        "project_scope": task.project_scope,
        "intent": task.intent,
        "status": task.status,
        "planner_mode": task.planner_mode,
        "plan_json": task.plan_json,
        "report_json": task.report_json,
        "summary": task.summary,
        "error_message": task.error_message,
        "retry_count": task.retry_count,
        "max_retries": task.max_retries,
        "total_latency_ms": task.total_latency_ms,
        "created_at": task.created_at.isoformat(),
        "started_at": task.started_at.isoformat() if task.started_at else None,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
        "steps": [
            {
                "id": s.id,
                "step_index": s.step_index,
                "title": s.title,
                "description": s.description,
                "tool_name": s.tool_name,
                "arguments_json": s.arguments_json,
                "risk_level": s.risk_level,
                "outcome_kind": s.outcome_kind,
                "status": s.status,
                "validation_status": s.validation_status,
                "output_json": s.output_json,
                "error_message": s.error_message,
                "latency_ms": s.latency_ms,
                "retries": s.retries,
                "started_at": s.started_at.isoformat() if s.started_at else None,
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            }
            for s in task.steps
        ],
        "approvals": [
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
                "decided_by": a.decided_by,
                "decision_note": a.decision_note,
                "created_at": a.created_at.isoformat(),
                "decided_at": a.decided_at.isoformat() if a.decided_at else None,
            }
            for a in task.approvals
        ],
    }


def create_task_record(
    db: Session,
    *,
    user_id: int,
    user_request: str,
    conversation_id: int | None = None,
    project_scope: str = "default",
) -> Task:
    task = Task(
        id=str(uuid.uuid4()),
        user_id=user_id,
        conversation_id=conversation_id,
        user_request=user_request,
        project_scope=project_scope,
        status="PENDING",
        max_retries=get_settings().jarvis_max_task_retries,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


async def run_task_pipeline(task_id: str, actor: str, actor_role: str, user_id: int) -> dict[str, Any]:
    """Run the LangGraph pipeline for a newly created task and broadcast live events."""
    db = get_session_factory()()
    t0 = time.perf_counter()
    try:
        task = db.get(Task, task_id)
        if task is None:
            raise ValueError(f"Task {task_id} not found")
        task.status = "PLANNING"
        task.started_at = datetime.now(timezone.utc)
        db.commit()

        await event_bus.publish("task.updated", {"task_id": task_id, "status": "PLANNING"})

        initial_state: AgentState = {
            "task_id": task_id,
            "user_id": user_id,
            "actor": actor,
            "actor_role": actor_role,
            "conversation_id": task.conversation_id,
            "project_scope": task.project_scope,
            "user_request": task.user_request,
            "approved_step_indices": [],
            "rejected_step_indices": [],
            "max_retries": task.max_retries,
            "retry_count": 0,
            "pipeline_trace": [],
            "step_results": [],
            "errors": [],
        }

        final_state = await jarvis_graph.ainvoke(initial_state)
        return await _finalize_or_pause(db, task_id, final_state, t0)
    except Exception as exc:
        logger.exception("Task pipeline crashed", extra={"task_id": task_id})
        task = db.get(Task, task_id)
        if task:
            task.status = "FAILED"
            task.error_message = str(exc)
            task.summary = f"Execution error: {exc}"
            task.completed_at = datetime.now(timezone.utc)
            task.total_latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            db.commit()
            payload = serialize_task(task)
            await event_bus.publish("task.updated", payload)
            return payload
        raise
    finally:
        db.close()


async def resume_task_after_approval(
    approval_id: int,
    *,
    decision: str,
    decided_by: str,
    decider_role: str,
    note: str = "",
) -> dict[str, Any]:
    """Apply an approval decision and resume the paused LangGraph task."""
    db = get_session_factory()()
    t0 = time.perf_counter()
    try:
        approval = db.get(ApprovalRequest, approval_id)
        if approval is None:
            raise ValueError(f"Approval {approval_id} not found")
        if approval.status != "PENDING":
            raise ValueError(f"Approval {approval_id} was already decided ({approval.status})")

        step = db.get(TaskStep, approval.step_id)
        task = db.get(Task, approval.task_id)
        if task is None or step is None:
            raise ValueError("Associated task or step not found")

        approval.status = "APPROVED" if decision == "approve" else "REJECTED"
        approval.decided_by = decided_by
        approval.decision_note = note
        approval.decided_at = datetime.now(timezone.utc)

        db.add(
            AuditLog(
                actor=decided_by,
                actor_role=decider_role,
                action=f"approval.{approval.status.lower()}",
                resource_type="approval_request",
                resource_id=str(approval.id),
                status="ok",
                details_json={"task_id": task.id, "tool_name": approval.tool_name, "note": note},
            )
        )
        task.status = "RUNNING"
        db.commit()

        state = _PAUSED_STATES.pop(task.id, None)
        if state is None:
            # Reconstruct minimal resume state from database if server restarted while waiting
            steps_db = list(
                db.scalars(select(TaskStep).where(TaskStep.task_id == task.id).order_by(TaskStep.step_index)).all()
            )
            state = {
                "task_id": task.id,
                "user_id": task.user_id,
                "actor": decided_by,
                "actor_role": decider_role,
                "conversation_id": task.conversation_id,
                "project_scope": task.project_scope,
                "user_request": task.user_request,
                "intent": task.intent,
                "planner_mode": task.planner_mode,
                "plan": task.plan_json,
                "selected_steps": [
                    {
                        "id": s.id,
                        "step_index": s.step_index,
                        "title": s.title,
                        "description": s.description,
                        "tool_name": s.tool_name,
                        "arguments": s.arguments_json,
                        "risk_level": s.risk_level,
                    }
                    for s in steps_db
                ],
                "current_step_index": step.step_index,
                "approved_step_indices": [],
                "rejected_step_indices": [],
                "step_results": [
                    {
                        "step_index": s.step_index,
                        "title": s.title,
                        "tool_name": s.tool_name,
                        "outcome_kind": s.outcome_kind,
                        "success": s.status == "COMPLETED",
                        "summary": s.error_message or s.title,
                        "error": s.error_message,
                    }
                    for s in steps_db
                    if s.step_index < step.step_index
                ],
                "errors": [],
                "max_retries": task.max_retries,
                "retry_count": task.retry_count,
                "pipeline_trace": [],
            }

        approved_list = list(state.get("approved_step_indices") or [])
        rejected_list = list(state.get("rejected_step_indices") or [])
        if decision == "approve":
            if step.step_index not in approved_list:
                approved_list.append(step.step_index)
        else:
            if step.step_index not in rejected_list:
                rejected_list.append(step.step_index)

        state["approved_step_indices"] = approved_list
        state["rejected_step_indices"] = rejected_list
        state["paused_for_approval"] = False
        # Use approving actor role for the approved step execution if higher
        state["actor_role"] = decider_role
        state["actor"] = decided_by

        final_state = await jarvis_graph.ainvoke(state)
        return await _finalize_or_pause(db, task.id, final_state, t0)
    finally:
        db.close()


async def _finalize_or_pause(db: Session, task_id: str, final_state: AgentState, t0: float) -> dict[str, Any]:
    db.expire_all()
    task = db.get(Task, task_id)
    assert task is not None
    elapsed = round((time.perf_counter() - t0) * 1000, 1)
    task.total_latency_ms = round((task.total_latency_ms or 0.0) + elapsed, 1)
    task.retry_count = int(final_state.get("retry_count", task.retry_count or 0))

    if final_state.get("paused_for_approval"):
        task.status = "WAITING_FOR_APPROVAL"
        task.summary = "Waiting for explicit human approval before executing restricted action."
        task.report_json = {"pipeline_trace": final_state.get("pipeline_trace", [])}
        _PAUSED_STATES[task_id] = dict(final_state)
        db.commit()
        db.expire_all()
        task = db.get(Task, task_id)
        assert task is not None
        payload = serialize_task(task)
        await event_bus.publish("approval.requested", {"task_id": task_id, "approval_id": final_state.get("pending_approval_id"), "task": payload})
        await event_bus.publish("task.updated", payload)
        return payload

    task.status = str(final_state.get("status", "COMPLETED"))
    task.summary = str(final_state.get("summary", ""))
    task.report_json = final_state.get("report", {})
    if final_state.get("errors"):
        task.error_message = "; ".join(final_state["errors"])[:2000]
    task.completed_at = datetime.now(timezone.utc)
    db.commit()

    # Append assistant report message to conversation if linked
    if task.conversation_id is not None:
        db.add(
            Message(
                conversation_id=task.conversation_id,
                role="assistant",
                content=task.summary or f"Task finished with status {task.status}.",
                input_mode="text",
                task_id=task.id,
                metadata_json={
                    "status": task.status,
                    "planner_mode": task.planner_mode,
                    "intent": task.intent,
                    "counts": (task.report_json or {}).get("counts", {}),
                },
            )
        )
        db.commit()

    db.expire_all()
    task = db.get(Task, task_id)
    assert task is not None
    payload = serialize_task(task)
    await event_bus.publish("task.updated", payload)
    return payload
