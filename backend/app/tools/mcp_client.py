"""MCP-compatible JSON-RPC 2.0 client adapter for external tool servers."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.config import get_settings


class McpHttpClient:
    """Connects to an optional external MCP server over HTTP JSON-RPC 2.0."""

    def __init__(self, endpoint_url: str | None = None) -> None:
        self._endpoint = endpoint_url

    @property
    def endpoint(self) -> str:
        return (self._endpoint if self._endpoint is not None else get_settings().jarvis_mcp_server_url).strip()

    @property
    def configured(self) -> bool:
        return bool(self.endpoint)

    async def list_tools(self) -> list[dict[str, Any]]:
        if not self.configured:
            return []
        payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(self.endpoint, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return (data.get("result") or {}).get("tools", [])

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if not self.configured:
            raise RuntimeError("JARVIS_MCP_SERVER_URL is not configured.")
        payload = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(self.endpoint, json=payload)
            resp.raise_for_status()
            return resp.json()

    async def health_check(self) -> dict[str, Any]:
        if not self.configured:
            return {"status": "unconfigured", "message": "Set JARVIS_MCP_SERVER_URL to connect an MCP server."}
        try:
            tools = await self.list_tools()
            return {"status": "connected", "message": f"Connected to MCP server ({len(tools)} tool(s) discovered).", "tool_count": len(tools)}
        except Exception as exc:
            return {"status": "error", "message": str(exc)}
