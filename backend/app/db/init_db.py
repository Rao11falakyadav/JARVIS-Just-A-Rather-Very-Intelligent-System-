"""Database initialization and safe first-run bootstrap."""

from __future__ import annotations

import logging
import secrets

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import Role, hash_password
from app.db.models import IntegrationConfig, MemoryItem, User
from app.db.session import Base, get_engine, get_session_factory

logger = logging.getLogger("jarvis.db.init")

DEFAULT_INTEGRATIONS = [
    {
        "name": "github",
        "display_name": "GitHub",
        "category": "engineering",
        "env_vars_json": ["GITHUB_TOKEN", "GITHUB_DEFAULT_ORG"],
    },
    {
        "name": "gmail",
        "display_name": "Gmail",
        "category": "workspace",
        "env_vars_json": ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"],
    },
    {
        "name": "google_calendar",
        "display_name": "Google Calendar",
        "category": "workspace",
        "env_vars_json": ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"],
    },
    {
        "name": "slack",
        "display_name": "Slack",
        "category": "communications",
        "env_vars_json": ["SLACK_BOT_TOKEN", "SLACK_WEBHOOK_URL"],
    },
    {
        "name": "rest_api",
        "display_name": "REST API Connector",
        "category": "platform",
        "env_vars_json": ["JARVIS_REST_ALLOWLIST"],
    },
    {
        "name": "external_db",
        "display_name": "External SQL Database",
        "category": "data",
        "env_vars_json": ["JARVIS_EXTERNAL_DB_URL"],
    },
    {
        "name": "mcp_server",
        "display_name": "MCP Server",
        "category": "tools",
        "env_vars_json": ["JARVIS_MCP_SERVER_URL"],
    },
]


def init_db() -> None:
    """Create tables if missing and seed initial admin user + integration registry."""
    settings = get_settings()
    engine = get_engine()
    Base.metadata.create_all(bind=engine)

    session = get_session_factory()()
    try:
        # Ensure JWT secret is generated early
        settings.get_jwt_secret()

        admin_user = session.scalar(select(User).where(User.username == settings.jarvis_admin_username))
        if admin_user is None:
            if settings.jarvis_admin_password:
                password = settings.jarvis_admin_password
            else:
                password = secrets.token_urlsafe(14)
                cred_file = settings.data_path / "initial_admin_credentials.txt"
                cred_file.write_text(
                    "JARVIS Initial Administrator Credentials\n"
                    f"Username: {settings.jarvis_admin_username}\n"
                    f"Password: {password}\n"
                    "Change this password via Settings or JARVIS_ADMIN_PASSWORD in .env, then delete this file.\n",
                    encoding="utf-8",
                )
                logger.warning(
                    "Generated initial admin credentials file at data/initial_admin_credentials.txt",
                    extra={"event": "bootstrap_admin_created"},
                )
            admin_user = User(
                username=settings.jarvis_admin_username,
                password_hash=hash_password(password),
                role=Role.ADMIN.value,
                is_active=True,
            )
            session.add(admin_user)

        for item in DEFAULT_INTEGRATIONS:
            existing = session.scalar(select(IntegrationConfig).where(IntegrationConfig.name == item["name"]))
            if existing is None:
                session.add(
                    IntegrationConfig(
                        name=item["name"],
                        display_name=item["display_name"],
                        category=item["category"],
                        enabled=False,
                        config_json={},
                        env_vars_json=item["env_vars_json"],
                        last_check_status="unconfigured",
                        last_check_message="Configure required environment variables to enable.",
                    )
                )

        # Seed a single truthful system preference note if memory is empty
        has_pref = session.scalar(select(MemoryItem.id).limit(1))
        if has_pref is None:
            session.add(
                MemoryItem(
                    tier="preference",
                    key="hardware_profile",
                    content="Local-first 8 GB RAM profile: keep single-model concurrency and prefer lightweight embeddings.",
                    project_scope="default",
                    tags_json=["system", "hardware", "ollama"],
                    source="bootstrap",
                    created_by="system",
                )
            )

        session.commit()
    finally:
        session.close()
