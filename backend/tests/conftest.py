"""Pytest fixtures isolating DB, FAISS vector store, and sandbox workspace per test session."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.init_db import init_db
from app.db.session import reset_engine
from app.memory.vector_store import get_vector_store
from app.tools.registry import tool_registry


@pytest.fixture(scope="session")
def test_env(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("jarvis_test")
    data_dir = root / "data"
    sandbox_dir = root / "workspace_sandbox"
    data_dir.mkdir(parents=True, exist_ok=True)
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    (sandbox_dir / "sample.md").write_text(
        "# JARVIS Test Spec\nDeployment target uses SQLite locally and PostgreSQL in production.\n",
        encoding="utf-8",
    )

    os.environ["JARVIS_ENV"] = "test"
    os.environ["JARVIS_DATA_DIR"] = str(data_dir)
    os.environ["JARVIS_DATABASE_URL"] = f"sqlite:///{(data_dir / 'test_jarvis.db').as_posix()}"
    os.environ["JARVIS_ALLOWED_DIRS"] = str(sandbox_dir)
    os.environ["JARVIS_ADMIN_USERNAME"] = "admin"
    os.environ["JARVIS_ADMIN_PASSWORD"] = "TestAdminPass!2026"
    os.environ["JARVIS_JWT_SECRET"] = "test-jwt-secret-key-with-plenty-of-entropy-1234567890"
    os.environ["JARVIS_OLLAMA_BASE_URL"] = "http://127.0.0.1:1"  # unreachable for deterministic unit tests

    get_settings.cache_clear()
    reset_engine(os.environ["JARVIS_DATABASE_URL"])
    get_vector_store(reset_dir=data_dir / "faiss_index")
    tool_registry.refresh_defaults()
    init_db()
    return {"root": root, "data_dir": data_dir, "sandbox_dir": sandbox_dir}


@pytest.fixture()
def client(test_env):
    from app.main import create_app

    app = create_app()
    with TestClient(app) as tc:
        yield tc


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"username": "admin", "password": "TestAdminPass!2026"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
