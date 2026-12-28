"""LangGraph state definition for JARVIS autonomous execution pipeline."""

from __future__ import annotations

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    task_id: str
    user_id: int
    actor: str
    actor_role: str
    conversation_id: int | None
    project_scope: str
    user_request: str
    intent: str
    planner_mode: str  # ollama_langgraph | deterministic_fallback
    context: dict[str, Any]
    plan: dict[str, Any]
    selected_steps: list[dict[str, Any]]
    current_step_index: int
    approved_step_indices: list[int]
    rejected_step_indices: list[int]
    paused_for_approval: bool
    pending_approval_id: int | None
    status: str  # PENDING | PLANNING | RUNNING | WAITING_FOR_APPROVAL | COMPLETED | FAILED
    step_results: list[dict[str, Any]]
    retry_count: int
    max_retries: int
    errors: list[str]
    injection_warnings: list[str]
    memory_updated: bool
    summary: str
    report: dict[str, Any]
    pipeline_trace: list[dict[str, Any]]
