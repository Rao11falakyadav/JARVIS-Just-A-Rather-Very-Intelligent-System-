"""Sandboxed filesystem tools with path-traversal protection and approval-gated mutations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.errors import PermissionDeniedError
from app.core.security import Role, is_sensitive_filename, resolve_permitted_path
from app.tools.base import BaseTool, RiskLevel, ToolResult, ToolSpec


class SearchFilesTool(BaseTool):
    spec = ToolSpec(
        name="search_files",
        description="Search for files matching a glob/name query inside JARVIS permitted directories.",
        category="filesystem",
        risk_level=RiskLevel.LOW,
        requires_approval=False,
        min_role=Role.OPERATOR,
        parameters_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Substring or glob pattern (e.g. '*.md' or 'report')"},
                "directory": {"type": "string", "description": "Optional directory inside permitted workspace"},
            },
            "required": ["query"],
        },
    )

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        query = str(arguments.get("query", "*")).strip() or "*"
        raw_dir = arguments.get("directory")
        settings = get_settings()
        base_dirs = [resolve_permitted_path(str(raw_dir))] if raw_dir else settings.allowed_dirs_list

        matches: list[dict[str, Any]] = []
        q_lower = query.lower()
        for base in base_dirs:
            if not base.exists():
                continue
            for p in base.rglob("*"):
                if len(matches) >= 50:
                    break
                if p.is_file() and not is_sensitive_filename(p):
                    if p.match(query) or q_lower in p.name.lower() or query == "*":
                        matches.append(
                            {
                                "name": p.name,
                                "path": str(p),
                                "size_bytes": p.stat().st_size,
                            }
                        )
        return ToolResult(
            success=True,
            outcome_kind="executed",
            output={"matches": matches, "count": len(matches), "searched_dirs": [str(d) for d in base_dirs]},
            summary=f"Found {len(matches)} permitted file(s) matching '{query}'.",
            validation_passed=True,
        )


class ReadFileTool(BaseTool):
    spec = ToolSpec(
        name="read_file",
        description="Read text content of a permitted file inside JARVIS sandboxed directories (sensitive files blocked).",
        category="filesystem",
        risk_level=RiskLevel.LOW,
        requires_approval=False,
        min_role=Role.OPERATOR,
        parameters_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path relative to workspace_sandbox or inside allowed dirs"},
                "max_chars": {"type": "integer", "description": "Maximum characters to return (default 8000)"},
            },
            "required": ["path"],
        },
    )

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        raw_path = str(arguments.get("path", "")).strip()
        if not raw_path:
            return ToolResult(success=False, outcome_kind="failed", error="Missing 'path' argument.", validation_passed=False)
        max_chars = min(max(int(arguments.get("max_chars", 8000)), 100), 32000)
        try:
            target = resolve_permitted_path(raw_path)
        except PermissionDeniedError as exc:
            return ToolResult(success=False, outcome_kind="failed", error=exc.message, validation_passed=False)
        if is_sensitive_filename(target):
            return ToolResult(
                success=False,
                outcome_kind="failed",
                error=f"Reading sensitive file '{target.name}' is blocked by security policy.",
                validation_passed=False,
            )
        if not target.exists() or not target.is_file():
            return ToolResult(success=False, outcome_kind="failed", error=f"File not found: {target}", validation_passed=False)

        content = target.read_text(encoding="utf-8", errors="replace")
        truncated = len(content) > max_chars
        return ToolResult(
            success=True,
            outcome_kind="executed",
            output={
                "path": str(target),
                "size_bytes": target.stat().st_size,
                "truncated": truncated,
                "content": content[:max_chars],
            },
            summary=f"Read {min(len(content), max_chars)} chars from {target.name}.",
            validation_passed=True,
        )


class WriteFileTool(BaseTool):
    spec = ToolSpec(
        name="write_file",
        description="Create or overwrite a file inside JARVIS permitted directories. ALWAYS requires human approval.",
        category="filesystem",
        risk_level=RiskLevel.MEDIUM,
        requires_approval=True,
        min_role=Role.OPERATOR,
        parameters_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Target path inside permitted directories"},
                "content": {"type": "string", "description": "Text content to write"},
            },
            "required": ["path", "content"],
        },
    )

    def build_preview(self, arguments: dict[str, Any]) -> str:
        path = arguments.get("path", "")
        content = str(arguments.get("content", ""))
        return f"Action: WRITE FILE\nTarget: {path}\nBytes: {len(content.encode('utf-8'))}\n--- Content Preview ---\n{content[:1000]}"

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        raw_path = str(arguments.get("path", "")).strip()
        content = str(arguments.get("content", ""))
        try:
            target = resolve_permitted_path(raw_path)
        except PermissionDeniedError as exc:
            return ToolResult(success=False, outcome_kind="failed", error=exc.message, validation_passed=False)
        if is_sensitive_filename(target):
            return ToolResult(
                success=False,
                outcome_kind="failed",
                error=f"Writing sensitive file '{target.name}' is blocked by security policy.",
                validation_passed=False,
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        existed = target.exists()
        target.write_text(content, encoding="utf-8")
        verified_bytes = target.stat().st_size
        return ToolResult(
            success=True,
            outcome_kind="executed",
            output={"path": str(target), "overwrote": existed, "bytes_written": verified_bytes},
            summary=f"{'Updated' if existed else 'Created'} {target.name} ({verified_bytes} bytes verified on disk).",
            validation_passed=target.exists(),
        )


class DeleteFileTool(BaseTool):
    spec = ToolSpec(
        name="delete_file",
        description="Delete a file inside JARVIS permitted directories. ALWAYS requires explicit admin approval.",
        category="filesystem",
        risk_level=RiskLevel.HIGH,
        requires_approval=True,
        min_role=Role.ADMIN,
        parameters_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Target file inside permitted directories"},
            },
            "required": ["path"],
        },
    )

    def build_preview(self, arguments: dict[str, Any]) -> str:
        return f"Action: DELETE FILE (DESTRUCTIVE)\nTarget: {arguments.get('path', '')}"

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        raw_path = str(arguments.get("path", "")).strip()
        try:
            target = resolve_permitted_path(raw_path)
        except PermissionDeniedError as exc:
            return ToolResult(success=False, outcome_kind="failed", error=exc.message, validation_passed=False)
        if not target.exists() or not target.is_file():
            return ToolResult(success=False, outcome_kind="failed", error=f"File not found: {target}", validation_passed=False)
        target.unlink()
        deleted = not target.exists()
        return ToolResult(
            success=deleted,
            outcome_kind="executed" if deleted else "failed",
            output={"deleted_path": str(target), "verified_absent": deleted},
            summary=f"Deleted {target.name} (verified absent)." if deleted else f"Failed to remove {target.name}.",
            validation_passed=deleted,
        )
