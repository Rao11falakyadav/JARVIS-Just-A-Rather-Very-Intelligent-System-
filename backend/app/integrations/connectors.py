"""Modular enterprise connectors (GitHub, Slack, Gmail, Google Calendar, REST API, External SQL DB, MCP)."""

from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy import create_engine, text

from app.core.config import get_settings
from app.core.security import validate_outbound_url
from app.integrations.base import IntegrationConnector
from app.tools.mcp_client import McpHttpClient


class GitHubConnector(IntegrationConnector):
    name = "github"
    display_name = "GitHub"
    category = "engineering"
    required_env_vars = ["GITHUB_TOKEN"]
    capabilities = ["list_repos", "list_issues", "read_pull_requests"]

    def is_configured(self) -> bool:
        return bool(get_settings().github_token.strip())

    async def health_check(self) -> dict[str, Any]:
        token = get_settings().github_token.strip()
        if not token:
            return {"status": "unconfigured", "message": "Set GITHUB_TOKEN in .env to enable GitHub API access."}
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    "https://api.github.com/user",
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                )
            if resp.status_code == 200:
                login = resp.json().get("login", "unknown")
                return {"status": "connected", "message": f"Authenticated with GitHub API as '{login}'."}
            return {"status": "error", "message": f"GitHub API returned HTTP {resp.status_code}."}
        except Exception as exc:
            return {"status": "error", "message": str(exc)}


class SlackConnector(IntegrationConnector):
    name = "slack"
    display_name = "Slack"
    category = "communications"
    required_env_vars = ["SLACK_BOT_TOKEN"]
    capabilities = ["list_channels", "send_message (approval required)"]

    def is_configured(self) -> bool:
        s = get_settings()
        return bool(s.slack_bot_token.strip() or s.slack_webhook_url.strip())

    async def health_check(self) -> dict[str, Any]:
        s = get_settings()
        if s.slack_bot_token.strip():
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.post(
                        "https://slack.com/api/auth.test",
                        headers={"Authorization": f"Bearer {s.slack_bot_token.strip()}"},
                    )
                data = resp.json()
                if data.get("ok"):
                    return {"status": "connected", "message": f"Connected to Slack team '{data.get('team', 'unknown')}'."}
                return {"status": "error", "message": f"Slack error: {data.get('error', 'unknown')}"}
            except Exception as exc:
                return {"status": "error", "message": str(exc)}
        if s.slack_webhook_url.strip():
            return {"status": "configured_webhook", "message": "Incoming webhook URL set (send operations require approval)."}
        return {"status": "unconfigured", "message": "Set SLACK_BOT_TOKEN or SLACK_WEBHOOK_URL in .env."}


class GmailConnector(IntegrationConnector):
    name = "gmail"
    display_name = "Gmail"
    category = "workspace"
    required_env_vars = ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"]
    capabilities = ["search_threads", "draft_email", "send_email (approval required)"]

    def is_configured(self) -> bool:
        s = get_settings()
        return bool(s.google_client_id and s.google_client_secret and s.google_refresh_token)

    async def health_check(self) -> dict[str, Any]:
        if not self.is_configured():
            return {
                "status": "unconfigured",
                "message": "Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REFRESH_TOKEN in .env (OAuth adapter ready).",
            }
        return {"status": "configured_pending_oauth", "message": "OAuth credentials present; refresh token probe ready on first Gmail action."}


class GoogleCalendarConnector(IntegrationConnector):
    name = "google_calendar"
    display_name = "Google Calendar"
    category = "workspace"
    required_env_vars = ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"]
    capabilities = ["list_events", "create_event (approval required)"]

    def is_configured(self) -> bool:
        s = get_settings()
        return bool(s.google_client_id and s.google_client_secret and s.google_refresh_token)

    async def health_check(self) -> dict[str, Any]:
        if not self.is_configured():
            return {
                "status": "unconfigured",
                "message": "Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REFRESH_TOKEN in .env (extension point ready).",
            }
        return {"status": "configured_pending_oauth", "message": "OAuth credentials present; Calendar API adapter ready."}


class RestApiConnector(IntegrationConnector):
    name = "rest_api"
    display_name = "REST API Connector"
    category = "platform"
    required_env_vars = ["JARVIS_REST_ALLOWLIST"]
    capabilities = ["get_json", "post_json (approval required)"]

    def is_configured(self) -> bool:
        return len(get_settings().rest_allowlist_hosts) > 0

    async def health_check(self) -> dict[str, Any]:
        hosts = get_settings().rest_allowlist_hosts
        if not hosts:
            return {"status": "unconfigured", "message": "Set JARVIS_REST_ALLOWLIST (comma-separated hostnames) to allow outbound API calls."}
        return {"status": "configured", "message": f"Allowlist active for {len(hosts)} host(s): {', '.join(hosts)}"}

    async def request(self, method: str, url: str, params: dict[str, Any] | None = None, body: dict[str, Any] | None = None) -> dict[str, Any]:
        hosts = get_settings().rest_allowlist_hosts
        if not hosts:
            raise ValueError("JARVIS_REST_ALLOWLIST is empty; outbound REST calls are blocked.")
        safe_url = validate_outbound_url(url, allowlist_hosts=hosts, allow_localhost=False)
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.request(method.upper(), safe_url, params=params, json=body)
            return {
                "status_code": resp.status_code,
                "url": safe_url,
                "body_preview": resp.text[:4000],
            }


class ExternalDatabaseConnector(IntegrationConnector):
    name = "external_db"
    display_name = "External SQL Database"
    category = "data"
    required_env_vars = ["JARVIS_EXTERNAL_DB_URL"]
    capabilities = ["read_only_select_query"]

    def is_configured(self) -> bool:
        return bool(get_settings().jarvis_external_db_url.strip())

    async def health_check(self) -> dict[str, Any]:
        url = get_settings().jarvis_external_db_url.strip()
        if not url:
            return {"status": "unconfigured", "message": "Set JARVIS_EXTERNAL_DB_URL (read-only SQLAlchemy URL) in .env."}
        try:
            eng = create_engine(url, pool_pre_ping=True)
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            eng.dispose()
            return {"status": "connected", "message": "Successfully executed SELECT 1 health check."}
        except Exception as exc:
            return {"status": "error", "message": str(exc)}


class McpServerConnector(IntegrationConnector):
    name = "mcp_server"
    display_name = "MCP Server"
    category = "tools"
    required_env_vars = ["JARVIS_MCP_SERVER_URL"]
    capabilities = ["tools/list", "tools/call"]

    def is_configured(self) -> bool:
        return McpHttpClient().configured

    async def health_check(self) -> dict[str, Any]:
        return await McpHttpClient().health_check()
