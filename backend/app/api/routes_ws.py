"""Authenticated WebSocket channel for real-time tasks, approvals, and live telemetry."""

from __future__ import annotations

import json

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.errors import AuthenticationError
from app.core.events import event_bus
from app.core.security import decode_access_token
from app.monitoring.system import collect_system_snapshot

router = APIRouter(tags=["websocket"])


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket, token: str = Query(default="")) -> None:
    if not token:
        await ws.close(code=4401, reason="Missing authentication token")
        return
    try:
        claims = decode_access_token(token)
    except AuthenticationError:
        await ws.close(code=4401, reason="Invalid or expired token")
        return

    await event_bus.connect(ws)
    try:
        await ws.send_text(
            json.dumps(
                {
                    "type": "connection.ready",
                    "data": {
                        "user": claims.get("sub"),
                        "role": claims.get("role"),
                        "system": collect_system_snapshot(),
                    },
                }
            )
        )
        while True:
            raw = await ws.receive_text()
            if raw == "ping":
                await ws.send_text(json.dumps({"type": "pong", "data": collect_system_snapshot()}))
    except WebSocketDisconnect:
        await event_bus.disconnect(ws)
    except Exception:
        await event_bus.disconnect(ws)
