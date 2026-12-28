"""Controlled browser automation tool (Playwright when installed, honest SSRF-guarded HTTP fallback)."""

from __future__ import annotations

import importlib
import importlib.util
import re
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import PermissionDeniedError
from app.core.security import Role, detect_prompt_injection, validate_outbound_url
from app.tools.base import BaseTool, RiskLevel, ToolResult, ToolSpec


def playwright_available() -> bool:
    return importlib.util.find_spec("playwright") is not None


def _strip_html(html: str) -> tuple[str, str]:
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.IGNORECASE | re.DOTALL)
    title = re.sub(r"\s+", " ", title_match.group(1)).strip() if title_match else ""
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return title, text


class BrowserNavigateTool(BaseTool):
    spec = ToolSpec(
        name="browser_navigate",
        description="Navigate to an external HTTP/HTTPS URL (SSRF-protected) and extract title and text snapshot. Uses Playwright if installed, else HTTP fetch.",
        category="browser",
        risk_level=RiskLevel.MEDIUM,
        requires_approval=True,
        min_role=Role.OPERATOR,
        parameters_schema={
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Public HTTP/HTTPS URL"},
            },
            "required": ["url"],
        },
    )

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        settings = get_settings()
        if not settings.jarvis_enable_browser_automation:
            return ToolResult(success=False, outcome_kind="failed", error="Browser automation disabled by configuration.", validation_passed=False)

        raw_url = str(arguments.get("url", "")).strip()
        try:
            url = validate_outbound_url(raw_url, allow_localhost=False)
        except PermissionDeniedError as exc:
            return ToolResult(success=False, outcome_kind="failed", error=exc.message, validation_passed=False)

        engine = "httpx_fetch"
        title = ""
        text = ""
        status_code = 0

        if playwright_available():
            try:
                pw_mod = importlib.import_module("playwright.async_api")
                async_playwright = getattr(pw_mod, "async_playwright")

                engine = "playwright_chromium"
                async with async_playwright() as p:
                    browser = await p.chromium.launch(headless=True)
                    page = await browser.new_page()
                    resp = await page.goto(url, wait_until="domcontentloaded", timeout=settings.jarvis_tool_timeout_seconds * 1000)
                    status_code = resp.status if resp else 0
                    title = await page.title()
                    text = (await page.inner_text("body"))[:6000]
                    await browser.close()
            except Exception as exc:
                return ToolResult(
                    success=False,
                    outcome_kind="failed",
                    error=f"Playwright navigation failed: {exc}",
                    validation_passed=False,
                )
        else:
            try:
                async with httpx.AsyncClient(timeout=15.0, follow_redirects=False) as client:
                    resp = await client.get(url, headers={"User-Agent": "JARVIS-LocalAgent/0.1"})
                    status_code = resp.status_code
                    if 300 <= status_code < 400:
                        return ToolResult(
                            success=False,
                            outcome_kind="failed",
                            error=f"Redirect ({status_code}) blocked for SSRF safety. Provide final URL directly.",
                            validation_passed=False,
                        )
                    title, text = _strip_html(resp.text[:200000])
                    text = text[:6000]
            except Exception as exc:
                return ToolResult(success=False, outcome_kind="failed", error=f"HTTP fetch failed: {exc}", validation_passed=False)

        flags = detect_prompt_injection(text)
        return ToolResult(
            success=200 <= status_code < 400,
            outcome_kind="executed" if 200 <= status_code < 400 else "failed",
            output={
                "url": url,
                "engine": engine,
                "playwright_installed": playwright_available(),
                "status_code": status_code,
                "title": title,
                "text_excerpt": text[:4000],
                "injection_flags": flags,
            },
            summary=f"Fetched '{title or url}' (HTTP {status_code}) via {engine}.",
            validation_passed=200 <= status_code < 400,
        )
