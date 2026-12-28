"""End-to-end API, agent approval pause/resume, voice VAD, and eval tests."""

from __future__ import annotations

import io
import math
import struct
import wave

from fastapi.testclient import TestClient


def _make_wav_with_tone(duration_s: float = 0.6, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        n = int(duration_s * sample_rate)
        frames = bytearray()
        for i in range(n):
            t = i / sample_rate
            amp = 12000 if 0.15 <= t <= 0.45 else 10
            val = int(amp * math.sin(2 * math.pi * 440 * t))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def test_health_and_auth_required(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    unauth = client.get("/api/tasks")
    assert unauth.status_code == 401


def test_system_info_task_completes_honestly(client: TestClient, admin_headers: dict[str, str]):
    r = client.post("/api/tasks", json={"request": "Show system CPU and RAM resource usage"}, headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "COMPLETED"
    assert data["planner_mode"] == "deterministic_fallback"
    assert data["steps"][0]["tool_name"] == "get_system_info"
    assert data["steps"][0]["outcome_kind"] == "executed"
    assert data["steps"][0]["output_json"]["ram_total_mb"] > 0


def test_write_file_approval_pause_and_approve_resume(client: TestClient, admin_headers: dict[str, str], test_env):
    r = client.post(
        "/api/tasks",
        json={"request": "Create file hello_jarvis.txt with content: Hello from verified execution"},
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    paused = r.json()
    assert paused["status"] == "WAITING_FOR_APPROVAL"
    assert len(paused["approvals"]) == 1
    approval_id = paused["approvals"][0]["id"]

    # File MUST NOT exist prior to approval
    target = test_env["sandbox_dir"] / "hello_jarvis.txt"
    assert not target.exists()

    # Admin approves -> step executes -> file exists & verified
    resumed = client.post(
        f"/api/tasks/approvals/{approval_id}/decide",
        json={"decision": "approve", "note": "Approved in test"},
        headers=admin_headers,
    )
    assert resumed.status_code == 200, resumed.text
    done = resumed.json()
    assert done["status"] == "COMPLETED"
    assert target.exists()
    assert "Hello from verified execution" in target.read_text(encoding="utf-8")


def test_write_file_rejection_never_executes(client: TestClient, admin_headers: dict[str, str], test_env):
    r = client.post(
        "/api/tasks",
        json={"request": "Create file rejected_note.txt with content: Should not exist"},
        headers=admin_headers,
    )
    assert r.status_code == 200
    approval_id = r.json()["approvals"][0]["id"]
    decided = client.post(
        f"/api/tasks/approvals/{approval_id}/decide",
        json={"decision": "reject", "note": "Denied"},
        headers=admin_headers,
    )
    assert decided.status_code == 200
    body = decided.json()
    assert body["status"] == "FAILED"
    assert body["steps"][0]["outcome_kind"] == "skipped"
    assert not (test_env["sandbox_dir"] / "rejected_note.txt").exists()


def test_voice_vad_endpoint(client: TestClient, admin_headers: dict[str, str]):
    wav_bytes = _make_wav_with_tone()
    r = client.post(
        "/api/voice/transcribe",
        files={"file": ("probe.wav", wav_bytes, "audio/wav")},
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["vad"]["has_speech"] is True
    assert len(data["vad"]["segments"]) >= 1


def test_evals_suite_passes(client: TestClient, admin_headers: dict[str, str]):
    r = client.post("/api/monitoring/evals/run", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["pass_rate"] == 100.0, data


def test_websocket_auth_gate(client: TestClient, admin_headers: dict[str, str]):
    token = admin_headers["Authorization"].split(" ", 1)[1]
    with client.websocket_connect(f"/ws?token={token}") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "connection.ready"
        assert msg["data"]["user"] == "admin"


def test_rbac_viewer_cannot_send_chat_or_create_tasks(client: TestClient, admin_headers: dict[str, str]):
    r = client.post(
        "/api/auth/users",
        json={"username": "viewer1", "password": "ViewerPass!2026", "role": "viewer"},
        headers=admin_headers,
    )
    assert r.status_code == 200
    login = client.post("/api/auth/login", json={"username": "viewer1", "password": "ViewerPass!2026"})
    v_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    denied = client.post("/api/tasks", json={"request": "Show system info"}, headers=v_headers)
    assert denied.status_code == 403
    # Viewer CAN read tasks & health status
    ok_read = client.get("/api/tasks", headers=v_headers)
    assert ok_read.status_code == 200


def test_monitoring_overview_schema_complete(client: TestClient, admin_headers: dict[str, str]):
    r = client.get("/api/monitoring/overview", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    for key in ("system", "ollama", "llm", "agent"):
        assert key in data, f"Missing '{key}' in monitoring overview"
    for llm_key in ("calls", "requests", "errors", "avg_latency_ms", "avg_ttft_ms", "prompt_tokens", "output_tokens"):
        assert llm_key in data["llm"], f"Missing 'llm.{llm_key}'"
    for agent_key in ("total_tasks", "task_completion_rate", "retry_count", "tool_success_rate", "metric_history"):
        assert agent_key in data["agent"], f"Missing 'agent.{agent_key}'"
