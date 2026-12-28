"""Central tool registry with RBAC enforcement, MCP schema export, and audit logging."""

from __future__ import annotations

import time
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.db.models import AuditLog, ToolExecutionLog
from app.tools.base import BaseTool, ToolResult
from app.tools.browser import BrowserNavigateTool
from app.tools.computer import (
    DesktopActionTool,
    OpenAuthorizedAppTool,
    SystemInfoTool,
    TakeScreenshotTool,
)
from app.tools.documents import ExtractDocumentTool, SearchKnowledgeTool
from app.tools.filesystem import DeleteFileTool, ReadFileTool, SearchFilesTool, WriteFileTool
from app.tools.terminal import RunCommandTool


def _safe_args(arguments: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for k, v in arguments.items():
        if isinstance(v, str):
            cleaned[k] = redact_secrets(v)[:2000]
        else:
            cleaned[k] = v
    return cleaned


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}
        self.refresh_defaults()

    def refresh_defaults(self) -> None:
        self._tools.clear()
        for tool in [
            SystemInfoTool(),
            SearchFilesTool(),
            ReadFileTool(),
            WriteFileTool(),
            DeleteFileTool(),
            RunCommandTool(),
            ExtractDocumentTool(),
            SearchKnowledgeTool(),
            TakeScreenshotTool(),
            OpenAuthorizedAppTool(),
            DesktopActionTool(),
            BrowserNavigateTool(),
        ]:
            self.register(tool)

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.spec.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def list_tools(self) -> list[dict[str, Any]]:
        return [t.spec.model_dump(mode="json") for t in self._tools.values()]

    def export_mcp_tools(self) -> list[dict[str, Any]]:
        return [t.spec.to_mcp_schema() for t in self._tools.values()]

    def prompt_catalog(self) -> str:
        lines: list[str] = []
        for t in self._tools.values():
            status = "AVAILABLE" if t.spec.available else f"UNAVAILABLE ({t.spec.availability_note})"
            approval = "APPROVAL_REQUIRED" if t.spec.requires_approval else "AUTO_ALLOWED"
            lines.append(
                f"- {t.spec.name} [{t.spec.risk_level.value}, {approval}, {status}]: {t.spec.description} "
                f"Schema: {t.spec.parameters_schema}"
            )
        return "\n".join(lines)

    async def execute_with_audit(
        self,
        db: Session,
        *,
        tool_name: str,
        arguments: dict[str, Any],
        actor: str,
        actor_role: str,
        user_id: int | None = None,
        task_id: str | None = None,
        approved: bool = False,
        context: dict[str, Any] | None = None,
    ) -> tuple[str, ToolResult, float]:
        """Check permissions, execute tool if permitted, and record ToolExecutionLog + AuditLog."""
        tool = self.get(tool_name)
        if tool is None:
            res = ToolResult(
                success=False,
                outcome_kind="failed",
                error=f"Unknown tool '{tool_name}'.",
                validation_passed=False,
            )
            self._log(db, task_id, user_id, actor, tool_name, arguments, "LOW", "denied", False, False, 0.0, res.error, res.error or "")
            return "deny", res, 0.0

        decision, reason = tool.check_permission(actor_role, arguments, approved=approved)
        if decision == "require_approval":
            res = ToolResult(
                success=False,
                outcome_kind="approval_required",
                output={"reason": reason, "preview": tool.build_preview(arguments)},
                summary=reason,
                validation_passed=False,
            )
            self._log(db, task_id, user_id, actor, tool_name, arguments, tool.spec.risk_level.value, "approval_required", False, False, 0.0, None, reason)
            return decision, res, 0.0

        if decision == "deny":
            res = ToolResult(
                success=False,
                outcome_kind="failed",
                error=reason,
                summary=reason,
                validation_passed=False,
            )
            self._log(db, task_id, user_id, actor, tool_name, arguments, tool.spec.risk_level.value, "denied", False, False, 0.0, reason, reason)
            db.add(
                AuditLog(
                    actor=actor,
                    actor_role=actor_role,
                    action=f"tool.denied.{tool_name}",
                    resource_type="tool",
                    resource_id=tool_name,
                    status="denied",
                    details_json={"reason": reason, "task_id": task_id},
                )
            )
            db.commit()
            return decision, res, 0.0

        t0 = time.perf_counter()
        try:
            res = await tool.execute(arguments, context or {})
        except Exception as exc:
            res = ToolResult(
                success=False,
                outcome_kind="failed",
                error=redact_secrets(str(exc)),
                summary=f"Tool '{tool_name}' raised an exception.",
                validation_passed=False,
            )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        self._log(
            db,
            task_id,
            user_id,
            actor,
            tool_name,
            arguments,
            tool.spec.risk_level.value,
            "approved_and_allowed" if approved else "allowed",
            True,
            res.success,
            latency_ms,
            res.error,
            res.summary or (res.error or ""),
        )
        if tool.spec.risk_level.value in {"MEDIUM", "HIGH", "CRITICAL"}:
            db.add(
                AuditLog(
                    actor=actor,
                    actor_role=actor_role,
                    action=f"tool.execute.{tool_name}",
                    resource_type="tool",
                    resource_id=tool_name,
                    status="ok" if res.success else "error",
                    details_json={"task_id": task_id, "approved": approved, "latency_ms": latency_ms},
                )
            )
            db.commit()
        return decision, res, latency_ms

    def _log(
        self,
        db: Session,
        task_id: str | None,
        user_id: int | None,
        actor: str,
        tool_name: str,
        arguments: dict[str, Any],
        risk_level: str,
        permission_outcome: str,
        executed: bool,
        success: bool,
        latency_ms: float,
        error_message: str | None,
        output_summary: str,
    ) -> None:
        db.add(
            ToolExecutionLog(
                task_id=task_id,
                user_id=user_id,
                actor=actor,
                tool_name=tool_name,
                arguments_json=_safe_args(arguments),
                risk_level=risk_level,
                permission_outcome=permission_outcome,
                executed=executed,
                success=success,
                latency_ms=latency_ms,
                error_message=redact_secrets(error_message) if error_message else None,
                output_summary=redact_secrets(output_summary)[:500],
            )
        )
        db.commit()


tool_registry = ToolRegistry()
