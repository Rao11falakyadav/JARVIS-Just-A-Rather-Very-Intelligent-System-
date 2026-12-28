"""Controlled computer interaction tools: system info, screenshots, authorized app launch, approval-gated PyAutoGUI."""

from __future__ import annotations

import importlib
import importlib.util
import subprocess
import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.config import get_settings
from app.core.security import Role
from app.monitoring.system import collect_system_snapshot
from app.tools.base import BaseTool, RiskLevel, ToolResult, ToolSpec


def _pyautogui_available() -> bool:
    return importlib.util.find_spec("pyautogui") is not None


class SystemInfoTool(BaseTool):
    spec = ToolSpec(
        name="get_system_info",
        description="Read real-time CPU, RAM, disk, and JARVIS process resource metrics.",
        category="system",
        risk_level=RiskLevel.LOW,
        requires_approval=False,
        min_role=Role.VIEWER,
        parameters_schema={"type": "object", "properties": {}},
    )

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        snap = collect_system_snapshot()
        return ToolResult(
            success=True,
            outcome_kind="executed",
            output=snap,
            summary=(
                f"CPU {snap['cpu_percent']}%, RAM {snap['ram_used_mb']}/{snap['ram_total_mb']} MB "
                f"({snap['ram_percent']}%), Disk free {snap['disk_free_gb']} GB."
            ),
            validation_passed=True,
        )


class TakeScreenshotTool(BaseTool):
    spec = ToolSpec(
        name="take_screenshot",
        description="Capture a real desktop screenshot and save it to data/screenshots/. Requires approval.",
        category="computer",
        risk_level=RiskLevel.MEDIUM,
        requires_approval=True,
        min_role=Role.OPERATOR,
        parameters_schema={"type": "object", "properties": {}},
    )

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        settings = get_settings()
        shot_dir = settings.data_path / "screenshots"
        shot_dir.mkdir(parents=True, exist_ok=True)
        filename = f"shot_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.png"
        out_path = shot_dir / filename
        try:
            from PIL import ImageGrab

            img = ImageGrab.grab()
            img.save(out_path, format="PNG")
            w, h = img.size
        except Exception as exc:
            return ToolResult(
                success=False,
                outcome_kind="failed",
                error=f"Screenshot capture failed (headless or display restricted?): {exc}",
                validation_passed=False,
            )
        return ToolResult(
            success=out_path.exists(),
            outcome_kind="executed",
            output={"filename": filename, "path": str(out_path), "width": w, "height": h, "size_bytes": out_path.stat().st_size},
            summary=f"Captured screenshot {filename} ({w}x{h}).",
            validation_passed=out_path.exists() and out_path.stat().st_size > 0,
        )


class OpenAuthorizedAppTool(BaseTool):
    spec = ToolSpec(
        name="open_authorized_app",
        description="Launch an application explicitly listed in JARVIS_ALLOWED_APPS (e.g., notepad, calculator, explorer). Requires approval.",
        category="computer",
        risk_level=RiskLevel.MEDIUM,
        requires_approval=True,
        min_role=Role.OPERATOR,
        parameters_schema={
            "type": "object",
            "properties": {
                "app_name": {"type": "string", "description": "Friendly name from JARVIS_ALLOWED_APPS"},
            },
            "required": ["app_name"],
        },
    )

    def check_permission(self, actor_role: str, arguments: dict[str, Any], *, approved: bool = False) -> tuple[str, str]:
        app_name = str(arguments.get("app_name", "")).strip().lower()
        allowed = get_settings().allowed_apps_map
        if app_name not in allowed:
            return "deny", f"App '{app_name}' is not authorized. Allowed apps: {sorted(allowed.keys())}"
        return super().check_permission(actor_role, arguments, approved=approved)

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        app_name = str(arguments.get("app_name", "")).strip().lower()
        allowed = get_settings().allowed_apps_map
        executable = allowed.get(app_name)
        if not executable:
            return ToolResult(
                success=False,
                outcome_kind="failed",
                error=f"App '{app_name}' is not in JARVIS_ALLOWED_APPS.",
                validation_passed=False,
            )
        try:
            proc = subprocess.Popen([executable], shell=False)
            return ToolResult(
                success=True,
                outcome_kind="executed",
                output={"app_name": app_name, "executable": executable, "pid": proc.pid},
                summary=f"Launched authorized application '{app_name}' (PID {proc.pid}).",
                validation_passed=proc.pid > 0,
            )
        except Exception as exc:
            return ToolResult(success=False, outcome_kind="failed", error=str(exc), validation_passed=False)


class DesktopActionTool(BaseTool):
    def __init__(self) -> None:
        settings = get_settings()
        avail = settings.jarvis_enable_desktop_automation and _pyautogui_available()
        note = ""
        if not settings.jarvis_enable_desktop_automation:
            note = "Desktop automation disabled by JARVIS_ENABLE_DESKTOP_AUTOMATION=false."
        elif not _pyautogui_available():
            note = "Optional package 'pyautogui' not installed. Install with: uv pip install pyautogui"
        self.spec = ToolSpec(
            name="desktop_action",
            description="Perform controlled desktop GUI action (click/type) via PyAutoGUI with failsafe. Disabled by default; requires admin approval.",
            category="computer",
            risk_level=RiskLevel.HIGH,
            requires_approval=True,
            min_role=Role.ADMIN,
            parameters_schema={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["move", "click", "type"]},
                    "x": {"type": "integer"},
                    "y": {"type": "integer"},
                    "text": {"type": "string"},
                },
                "required": ["action"],
            },
            available=avail,
            availability_note=note,
        )

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        settings = get_settings()
        if not settings.jarvis_enable_desktop_automation:
            return ToolResult(success=False, outcome_kind="failed", error="Desktop automation disabled by policy.", validation_passed=False)
        if not _pyautogui_available():
            return ToolResult(
                success=False,
                outcome_kind="failed",
                error="pyautogui is not installed.",
                validation_passed=False,
            )
        pyautogui = importlib.import_module("pyautogui")
        pyautogui.FAILSAFE = True
        action = str(arguments.get("action", "")).lower()
        if action == "move":
            pyautogui.moveTo(int(arguments["x"]), int(arguments["y"]))
        elif action == "click":
            pyautogui.click(int(arguments["x"]), int(arguments["y"]))
        elif action == "type":
            pyautogui.write(str(arguments.get("text", "")), interval=0.02)
        else:
            return ToolResult(success=False, outcome_kind="failed", error=f"Unsupported desktop action: {action}", validation_passed=False)
        return ToolResult(
            success=True,
            outcome_kind="executed",
            output={"action": action},
            summary=f"Executed desktop action '{action}' with PyAutoGUI failsafe enabled.",
            validation_passed=True,
        )
