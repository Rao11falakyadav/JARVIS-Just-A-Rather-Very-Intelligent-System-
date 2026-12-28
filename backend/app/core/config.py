"""Environment-driven configuration for JARVIS.

Supports local workstation profiles (8 GB RAM) and enterprise customer
deployments via environment variables and `.env` files.
"""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_SANDBOX_DIR = PROJECT_ROOT / "workspace_sandbox"


def _parse_csv(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Environment & App
    jarvis_env: Literal["development", "staging", "production", "test"] = "development"
    jarvis_app_name: str = "JARVIS"
    jarvis_host: str = "127.0.0.1"
    jarvis_port: int = 8000
    jarvis_log_level: str = "INFO"
    jarvis_log_json: bool = True
    jarvis_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Authentication & Security
    jarvis_jwt_secret: str = ""
    jarvis_jwt_algorithm: str = "HS256"
    jarvis_jwt_expire_minutes: int = 480
    jarvis_admin_username: str = "admin"
    jarvis_admin_password: str = ""

    # Paths
    jarvis_data_dir: str = str(DEFAULT_DATA_DIR)

    # Database (SQLite local default; PostgreSQL-compatible URL)
    jarvis_database_url: str = f"sqlite:///{(DEFAULT_DATA_DIR / 'jarvis.db').as_posix()}"

    # Ollama Local LLM (use 127.0.0.1 on Windows to avoid IPv6 delay)
    jarvis_ollama_base_url: str = "http://127.0.0.1:11434"
    jarvis_ollama_model: str = "qwen2.5:3b"
    jarvis_ollama_timeout_seconds: float = 120.0
    jarvis_ollama_num_ctx: int = 2048
    # Keep the model warm briefly for consecutive requests, then release RAM.
    jarvis_ollama_keep_alive: str = "30s"
    jarvis_ollama_max_concurrent: int = 1

    # Memory & RAG
    jarvis_embedding_provider: Literal["tfidf_faiss", "ollama"] = "tfidf_faiss"
    jarvis_ollama_embed_model: str = "nomic-embed-text"
    jarvis_rag_top_k: int = 4
    jarvis_rag_chunk_size: int = 600
    jarvis_rag_chunk_overlap: int = 100
    jarvis_auto_memory_enabled: bool = True

    # Voice Intelligence
    jarvis_stt_provider: Literal["auto", "faster_whisper", "browser_only"] = "auto"
    jarvis_whisper_model: str = "tiny"
    jarvis_whisper_compute_type: str = "int8"
    jarvis_whisper_idle_unload_seconds: int = 120
    jarvis_tts_provider: Literal["auto", "piper", "browser_only"] = "auto"
    jarvis_piper_bin: str = ""
    jarvis_piper_model_path: str = ""

    # Computer & Sandbox Permissions
    jarvis_allowed_dirs: str = str(DEFAULT_SANDBOX_DIR)
    jarvis_allowed_apps: str = "notepad=notepad.exe,calculator=calc.exe,explorer=explorer.exe"
    jarvis_allowed_commands: str = (
        "python,py,git status,git log,git diff,dir,Get-ChildItem,Get-Date,"
        "whoami,hostname,node --version,npm --version"
    )
    jarvis_enable_browser_automation: bool = True
    jarvis_enable_desktop_automation: bool = False
    jarvis_tool_timeout_seconds: int = 30
    jarvis_max_task_retries: int = 2

    # Enterprise Integrations (configured via env vars; never hardcoded)
    github_token: str = Field(default="", repr=False)
    github_default_org: str = ""
    slack_bot_token: str = Field(default="", repr=False)
    slack_webhook_url: str = Field(default="", repr=False)
    google_client_id: str = ""
    google_client_secret: str = Field(default="", repr=False)
    google_refresh_token: str = Field(default="", repr=False)
    jarvis_external_db_url: str = Field(default="", repr=False)
    jarvis_rest_allowlist: str = ""
    jarvis_mcp_server_url: str = ""

    # Runtime-resolved JWT secret cache
    _resolved_jwt_secret: str | None = None

    @property
    def data_path(self) -> Path:
        p = Path(self.jarvis_data_dir)
        if not p.is_absolute():
            p = (PROJECT_ROOT / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def cors_origins_list(self) -> list[str]:
        return _parse_csv(self.jarvis_cors_origins)

    @property
    def allowed_dirs_list(self) -> list[Path]:
        dirs: list[Path] = []
        for raw in _parse_csv(self.jarvis_allowed_dirs):
            p = Path(raw)
            if not p.is_absolute():
                p = (PROJECT_ROOT / p).resolve()
            else:
                p = p.resolve()
            p.mkdir(parents=True, exist_ok=True)
            dirs.append(p)
        return dirs

    @property
    def allowed_apps_map(self) -> dict[str, str]:
        mapping: dict[str, str] = {}
        for item in _parse_csv(self.jarvis_allowed_apps):
            if "=" in item:
                k, v = item.split("=", 1)
                if k.strip() and v.strip():
                    mapping[k.strip().lower()] = v.strip()
        return mapping

    @property
    def allowed_commands_list(self) -> list[str]:
        return [c.lower() for c in _parse_csv(self.jarvis_allowed_commands)]

    @property
    def rest_allowlist_hosts(self) -> list[str]:
        return [h.lower() for h in _parse_csv(self.jarvis_rest_allowlist)]

    @property
    def database_url_resolved(self) -> str:
        url = self.jarvis_database_url
        if url.startswith("sqlite:///./"):
            rel = url.removeprefix("sqlite:///./")
            target = (PROJECT_ROOT / rel).resolve()
            target.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{target.as_posix()}"
        if url.startswith("sqlite:///") and not url.startswith("sqlite:///:memory:"):
            raw_path = url.removeprefix("sqlite:///")
            p = Path(raw_path)
            p.parent.mkdir(parents=True, exist_ok=True)
        return url

    def get_jwt_secret(self) -> str:
        """Return configured JWT secret or persist a generated one in data/.jwt_secret."""
        if self.jarvis_jwt_secret:
            return self.jarvis_jwt_secret
        if self._resolved_jwt_secret:
            return self._resolved_jwt_secret
        secret_file = self.data_path / ".jwt_secret"
        if secret_file.exists():
            stored = secret_file.read_text(encoding="utf-8").strip()
            if len(stored) >= 32:
                object.__setattr__(self, "_resolved_jwt_secret", stored)
                return stored
        generated = secrets.token_urlsafe(48)
        secret_file.write_text(generated, encoding="utf-8")
        object.__setattr__(self, "_resolved_jwt_secret", generated)
        return generated

    def public_summary(self) -> dict:
        """Safe non-secret configuration view for the Settings UI."""
        return {
            "env": self.jarvis_env,
            "app_name": self.jarvis_app_name,
            "ollama_base_url": self.jarvis_ollama_base_url,
            "ollama_model": self.jarvis_ollama_model,
            "ollama_num_ctx": self.jarvis_ollama_num_ctx,
            "ollama_keep_alive": self.jarvis_ollama_keep_alive,
            "ollama_max_concurrent": self.jarvis_ollama_max_concurrent,
            "embedding_provider": self.jarvis_embedding_provider,
            "ollama_embed_model": self.jarvis_ollama_embed_model,
            "rag_top_k": self.jarvis_rag_top_k,
            "rag_chunk_size": self.jarvis_rag_chunk_size,
            "auto_memory_enabled": self.jarvis_auto_memory_enabled,
            "stt_provider": self.jarvis_stt_provider,
            "whisper_model": self.jarvis_whisper_model,
            "tts_provider": self.jarvis_tts_provider,
            "allowed_dirs": [str(d) for d in self.allowed_dirs_list],
            "allowed_apps": self.allowed_apps_map,
            "allowed_commands": self.allowed_commands_list,
            "enable_browser_automation": self.jarvis_enable_browser_automation,
            "enable_desktop_automation": self.jarvis_enable_desktop_automation,
            "tool_timeout_seconds": self.jarvis_tool_timeout_seconds,
            "max_task_retries": self.jarvis_max_task_retries,
            "database_dialect": "postgresql" if "postgres" in self.jarvis_database_url else "sqlite",
            "rest_allowlist": self.rest_allowlist_hosts,
            "mcp_server_configured": bool(self.jarvis_mcp_server_url),
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
