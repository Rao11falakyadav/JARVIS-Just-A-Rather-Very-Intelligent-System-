"""Database-backed telemetry aggregation: latency percentiles, tool stats, task stats, error rates."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.db.models import AuditLog, EvalRun, MetricSample, Task, ToolExecutionLog
from app.monitoring.system import collect_system_snapshot


def record_metric_sample(db: Session, *, ollama_online: bool = False, ollama_loaded_model: str = "") -> MetricSample:
    snap = collect_system_snapshot()
    sample = MetricSample(
        cpu_percent=snap["cpu_percent"],
        ram_used_mb=snap["ram_used_mb"],
        ram_total_mb=snap["ram_total_mb"],
        ram_percent=snap["ram_percent"],
        disk_percent=snap["disk_percent"],
        process_rss_mb=snap["process_rss_mb"],
        ollama_online=ollama_online,
        ollama_loaded_model=ollama_loaded_model,
    )
    db.add(sample)
    db.commit()
    db.refresh(sample)
    # Keep last 300 samples so SQLite stays tiny
    cutoff = db.scalar(select(MetricSample.id).order_by(MetricSample.id.desc()).offset(299).limit(1))
    if cutoff is not None:
        db.query(MetricSample).filter(MetricSample.id < cutoff).delete(synchronize_session=False)
        db.commit()
    return sample


def _percentiles(values: list[float]) -> dict[str, float]:
    if not values:
        return {"avg_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}
    arr = np.array(values, dtype=np.float64)
    return {
        "avg_ms": round(float(np.mean(arr)), 1),
        "p50_ms": round(float(np.percentile(arr, 50)), 1),
        "p95_ms": round(float(np.percentile(arr, 95)), 1),
        "max_ms": round(float(np.max(arr)), 1),
    }


def get_agent_stats(db: Session) -> dict[str, Any]:
    tasks = list(db.scalars(select(Task).order_by(desc(Task.created_at)).limit(500)).all())
    by_status: dict[str, int] = {
        "PENDING": 0,
        "PLANNING": 0,
        "RUNNING": 0,
        "WAITING_FOR_APPROVAL": 0,
        "COMPLETED": 0,
        "FAILED": 0,
    }
    latencies: list[float] = []
    for t in tasks:
        by_status[t.status] = by_status.get(t.status, 0) + 1
        if t.total_latency_ms > 0:
            latencies.append(t.total_latency_ms)

    tool_logs = list(db.scalars(select(ToolExecutionLog).order_by(desc(ToolExecutionLog.created_at)).limit(500)).all())
    tool_breakdown: dict[str, dict[str, Any]] = {}
    tool_latencies: list[float] = []
    tool_errors = 0
    executed_tools = 0
    successful_tools = 0
    for log in tool_logs:
        entry = tool_breakdown.setdefault(
            log.tool_name,
            {"tool_name": log.tool_name, "calls": 0, "executed": 0, "succeeded": 0, "failed": 0, "denied": 0, "approval_required": 0, "avg_ms": 0.0, "_lat": []},
        )
        entry["calls"] += 1
        if log.executed:
            executed_tools += 1
            entry["executed"] += 1
            if log.success:
                successful_tools += 1
                entry["succeeded"] += 1
            else:
                entry["failed"] += 1
                tool_errors += 1
            if log.latency_ms > 0:
                entry["_lat"].append(log.latency_ms)
                tool_latencies.append(log.latency_ms)
        if log.permission_outcome == "denied":
            entry["denied"] += 1
        elif log.permission_outcome == "approval_required":
            entry["approval_required"] += 1

    tool_stats_list: list[dict[str, Any]] = []
    for entry in tool_breakdown.values():
        lats = entry.pop("_lat")
        entry["avg_ms"] = round(float(np.mean(lats)), 1) if lats else 0.0
        tool_stats_list.append(entry)
    tool_stats_list.sort(key=lambda x: x["calls"], reverse=True)

    latest_eval = db.scalar(select(EvalRun).order_by(desc(EvalRun.id)).limit(1))
    completed = by_status.get("COMPLETED", 0)
    terminal = completed + by_status.get("FAILED", 0)
    samples = list(db.scalars(select(MetricSample).order_by(desc(MetricSample.id)).limit(60)).all())
    samples.reverse()

    recent_errors = list(
        db.scalars(
            select(ToolExecutionLog)
            .where(ToolExecutionLog.error_message.is_not(None))
            .order_by(desc(ToolExecutionLog.id))
            .limit(20)
        ).all()
    )
    recent_audits = list(db.scalars(select(AuditLog).order_by(desc(AuditLog.id)).limit(50)).all())

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_tasks": len(tasks),
        "task_completion_rate": round(completed / terminal * 100, 1) if terminal else None,
        "retry_count": sum(int(t.retry_count or 0) for t in tasks),
        "tasks_by_status": by_status,
        "task_latency": _percentiles(latencies),
        "total_tool_events": len(tool_logs),
        "tool_errors": tool_errors,
        "tool_success_rate": round(successful_tools / executed_tools * 100, 1) if executed_tools else None,
        "tool_latency": _percentiles(tool_latencies),
        "tool_stats": tool_stats_list,
        "latest_eval": (
            {
                "id": latest_eval.id,
                "total_cases": latest_eval.total_cases,
                "passed_cases": latest_eval.passed_cases,
                "pass_rate": latest_eval.pass_rate,
                "model_used": latest_eval.model_used,
                "created_at": latest_eval.created_at.isoformat(),
            }
            if latest_eval
            else None
        ),
        "metric_history": [
            {
                "ts": s.created_at.isoformat(),
                "cpu_percent": s.cpu_percent,
                "ram_percent": s.ram_percent,
                "ram_used_mb": s.ram_used_mb,
                "process_rss_mb": s.process_rss_mb,
                "ollama_online": s.ollama_online,
                "ollama_loaded_model": s.ollama_loaded_model,
            }
            for s in samples
        ],
        "recent_errors": [
            {
                "id": e.id,
                "tool_name": e.tool_name,
                "error_message": e.error_message,
                "task_id": e.task_id,
                "created_at": e.created_at.isoformat(),
            }
            for e in recent_errors
        ],
        "recent_audits": [
            {
                "id": a.id,
                "actor": a.actor,
                "actor_role": a.actor_role,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "status": a.status,
                "details": a.details_json,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_audits
        ],
    }
