"""Base tool protocol, risk levels, permission policy, and MCP-compatible tool schema."""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from app.core.security import Role, has_role


class RiskLevel(str, Enum):
    LOW = "LOW"            # Read-only inside sandbox, system info, doc search
    MEDIUM = "MEDIUM"      # File writes in sandbox, browser navigation, REST GET
    HIGH = "HIGH"          # Terminal commands, desktop actions, deleting files, external POST/messages
    CRITICAL = "CRITICAL"  # Destructive / privileged system operations


class ToolResult(BaseModel):
    success: bool
    outcome_kind: str = "executed"  # executed | failed | simulated | approval_required
    output: dict[str, Any] = Field(default_factory=dict)
    summary: str = ""
    error: str | None = None
    validation_passed: bool = True


class ToolSpec(BaseModel):
    name: str
    description: str
    category: str
    risk_level: RiskLevel
    requires_approval: bool = False
    min_role: Role = Role.OPERATOR
    parameters_schema: dict[str, Any] = Field(default_factory=dict)
    available: bool = True
    availability_note: str = ""

    def to_mcp_schema(self) -> dict[str, Any]:
        """Export tool definition in MCP `tools/list` JSON-RPC schema format."""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.parameters_schema or {"type": "object", "properties": {}},
            "annotations": {
                "category": self.category,
                "riskLevel": self.risk_level.value,
                "requiresApproval": self.requires_approval,
                "minRole": self.min_role.value,
            },
        }


class BaseTool(ABC):
    spec: ToolSpec

    def check_permission(self, actor_role: str, arguments: dict[str, Any], *, approved: bool = False) -> tuple[str, str]:
        """Return `(decision, reason)` where decision is `allow`, `require_approval`, or `deny`."""
        if not self.spec.available:
            return "deny", self.spec.availability_note or f"Tool '{self.spec.name}' is unavailable in this environment."
        if not has_role(actor_role, self.spec.min_role):
            return "deny", f"Role '{actor_role}' lacks required privilege '{self.spec.min_role.value}' for '{self.spec.name}'."
        if self.spec.requires_approval and not approved:
            return "require_approval", f"Tool '{self.spec.name}' ({self.spec.risk_level.value} risk) requires explicit human approval."
        return "allow", "Permitted by least-privilege tool policy."

    def build_preview(self, arguments: dict[str, Any]) -> str:
        import json

        return f"Tool: {self.spec.name}\nRisk: {self.spec.risk_level.value}\nArguments:\n{json.dumps(arguments, indent=2, default=str)[:1200]}"

    @abstractmethod
    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        """Execute the real action and return a verified ToolResult."""
