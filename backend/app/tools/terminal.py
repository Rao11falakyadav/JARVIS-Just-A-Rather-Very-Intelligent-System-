"""Approval-gated, allowlist-restricted terminal command runner (no shell injection)."""

from __future__ import annotations

import asyncio
import re
import shlex
import subprocess
from typing import Any

from app.core.config import get_settings
from app.core.security import Role
from app.tools.base import BaseTool, RiskLevel, ToolResult, ToolSpec

BLOCKED_METACHARS = re.compile(r"(&&|\|\||[;|<>`]|(\$\())")
POWERSHELL_PREFIXES = ("get-childitem", "get-date", "dir")


def validate_command(command: str) -> tuple[bool, str]:
    cleaned = command.strip()
    if not cleaned:
        return False, "Command is empty."
    if BLOCKED_METACHARS.search(cleaned):
        return False, "Command contains disallowed shell chaining/redirection metacharacters."
    lower = cleaned.lower()
    allowed = get_settings().allowed_commands_list
    if not any(lower == prefix or lower.startswith(f"{prefix} ") for prefix in allowed):
        return False, f"Command is not in JARVIS_ALLOWED_COMMANDS allowlist: {allowed}"
    return True, "Allowlisted"


class RunCommandTool(BaseTool):
    spec = ToolSpec(
        name="run_command",
        description="Execute an allowlisted terminal command inside the permitted workspace. ALWAYS requires human approval.",
        category="terminal",
        risk_level=RiskLevel.HIGH,
        requires_approval=True,
        min_role=Role.OPERATOR,
        parameters_schema={
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Allowlisted command (no chaining operators)"},
            },
            "required": ["command"],
        },
    )

    def check_permission(self, actor_role: str, arguments: dict[str, Any], *, approved: bool = False) -> tuple[str, str]:
        ok, reason = validate_command(str(arguments.get("command", "")))
        if not ok:
            return "deny", reason
        return super().check_permission(actor_role, arguments, approved=approved)

    def build_preview(self, arguments: dict[str, Any]) -> str:
        cmd = str(arguments.get("command", ""))
        cwd = str(get_settings().allowed_dirs_list[0])
        return f"Action: RUN APPROVED COMMAND\nCWD: {cwd}\nCommand: {cmd}"

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        cmd = str(arguments.get("command", "")).strip()
        ok, reason = validate_command(cmd)
        if not ok:
            return ToolResult(success=False, outcome_kind="failed", error=reason, validation_passed=False)

        settings = get_settings()
        cwd = str(settings.allowed_dirs_list[0])
        timeout = settings.jarvis_tool_timeout_seconds
        lower = cmd.lower()

        if any(lower == p or lower.startswith(f"{p} ") for p in POWERSHELL_PREFIXES):
            argv = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd]
        else:
            argv = shlex.split(cmd, posix=False)
            argv = [a.strip('"').strip("'") for a in argv]

        def _run() -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                argv,
                cwd=cwd,
                shell=False,
                capture_output=True,
                text=True,
                timeout=timeout,
            )

        try:
            proc = await asyncio.to_thread(_run)
        except subprocess.TimeoutExpired:
            return ToolResult(
                success=False,
                outcome_kind="failed",
                error=f"Command timed out after {timeout}s.",
                validation_passed=False,
            )
        except FileNotFoundError as exc:
            return ToolResult(success=False, outcome_kind="failed", error=str(exc), validation_passed=False)

        stdout = (proc.stdout or "")[:8000]
        stderr = (proc.stderr or "")[:4000]
        success = proc.returncode == 0
        return ToolResult(
            success=success,
            outcome_kind="executed" if success else "failed",
            output={
                "command": cmd,
                "cwd": cwd,
                "returncode": proc.returncode,
                "stdout": stdout,
                "stderr": stderr,
            },
            summary=f"Command exited with code {proc.returncode}." if success else f"Command failed (exit {proc.returncode}).",
            error=stderr or f"Exit code {proc.returncode}" if not success else None,
            validation_passed=success,
        )
