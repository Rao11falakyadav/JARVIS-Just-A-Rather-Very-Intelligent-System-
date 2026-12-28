"""Pydantic v2 structured schemas for API requests, responses, and LLM plans."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

TaskStatus = Literal["PENDING", "PLANNING", "RUNNING", "WAITING_FOR_APPROVAL", "COMPLETED", "FAILED"]
OutcomeKind = Literal["planned", "simulated", "executed", "failed", "approval_required", "skipped"]
RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
MemoryTier = Literal["short_term", "preference", "project", "document", "execution"]


# ---------------------------------------------------------------------------
# Auth & Users
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class UserCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=256)
    role: Literal["viewer", "operator", "admin"] = "operator"


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


# ---------------------------------------------------------------------------
# Structured LLM Agent Planning Schemas
# ---------------------------------------------------------------------------

class PlannedStep(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    description: str = ""
    tool_name: str = Field(default="none", description="Exact registered tool name or 'none' for reasoning/synthesis")
    arguments: dict[str, Any] = Field(default_factory=dict)
    depends_on_previous: bool = False
    requires_approval_hint: bool = False


class ExecutionPlan(BaseModel):
    intent: str = Field(min_length=2, max_length=120)
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    needs_clarification: bool = False
    clarification_question: str | None = None
    direct_response: str | None = None
    reasoning: str = ""
    steps: list[PlannedStep] = Field(default_factory=list, max_length=8)


# ---------------------------------------------------------------------------
# Chat & Conversations
# ---------------------------------------------------------------------------

class ChatSendRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: int | None = None
    project_scope: str = Field(default="default", max_length=120)
    input_mode: Literal["text", "voice"] = "text"
    execute_as_task: bool = True


class ConversationOut(BaseModel):
    id: int
    title: str
    project_scope: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class MessageOut(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    input_mode: str
    task_id: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


# ---------------------------------------------------------------------------
# Tasks & Approvals
# ---------------------------------------------------------------------------

class TaskCreateRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)
    conversation_id: int | None = None
    project_scope: str = Field(default="default", max_length=120)
    input_mode: Literal["text", "voice"] = "text"


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=500)


class TaskStepOut(BaseModel):
    id: int
    step_index: int
    title: str
    description: str
    tool_name: str
    arguments_json: dict[str, Any]
    risk_level: str
    outcome_kind: str
    status: str
    validation_status: str
    output_json: dict[str, Any]
    error_message: str | None = None
    latency_ms: float
    retries: int
    started_at: datetime | None = None
    completed_at: datetime | None = None


class ApprovalOut(BaseModel):
    id: int
    task_id: str
    step_id: int
    tool_name: str
    risk_level: str
    reason: str
    arguments_json: dict[str, Any]
    preview_text: str
    status: str
    requested_by: str
    decided_by: str | None = None
    decision_note: str | None = None
    created_at: datetime
    decided_at: datetime | None = None


class TaskOut(BaseModel):
    id: str
    conversation_id: int | None = None
    user_request: str
    project_scope: str
    intent: str
    status: str
    planner_mode: str
    plan_json: dict[str, Any]
    report_json: dict[str, Any]
    summary: str
    error_message: str | None = None
    retry_count: int
    max_retries: int
    total_latency_ms: float
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    steps: list[TaskStepOut] = Field(default_factory=list)
    approvals: list[ApprovalOut] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Memory & RAG
# ---------------------------------------------------------------------------

class MemoryCreateRequest(BaseModel):
    tier: MemoryTier
    key: str = Field(min_length=1, max_length=180)
    content: str = Field(min_length=1, max_length=10000)
    project_scope: str = Field(default="default", max_length=120)
    tags: list[str] = Field(default_factory=list, max_length=20)
    source: str = Field(default="user", max_length=120)


class MemorySearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    project_scope: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)
    include_documents: bool = True


class MemoryOut(BaseModel):
    id: int
    tier: str
    key: str
    content: str
    project_scope: str
    tags_json: list[str]
    source: str
    created_by: str
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Tool Invocation & Integrations
# ---------------------------------------------------------------------------

class DirectToolInvokeRequest(BaseModel):
    tool_name: str = Field(min_length=1, max_length=100)
    arguments: dict[str, Any] = Field(default_factory=dict)


class IntegrationUpdateRequest(BaseModel):
    enabled: bool
    config: dict[str, Any] = Field(default_factory=dict)


class RestConnectorRequest(BaseModel):
    method: Literal["GET", "POST", "PUT", "DELETE"] = "GET"
    url: str
    params: dict[str, Any] = Field(default_factory=dict)
    body: dict[str, Any] | None = None


class SettingsUpdateRequest(BaseModel):
    ollama_model: str | None = None
    ollama_num_ctx: int | None = Field(default=None, ge=512, le=16384)
    auto_memory_enabled: bool | None = None
    enable_browser_automation: bool | None = None
    enable_desktop_automation: bool | None = None
