"""Registry of modular enterprise integration connectors."""

from __future__ import annotations

from app.integrations.base import IntegrationConnector
from app.integrations.connectors import (
    ExternalDatabaseConnector,
    GitHubConnector,
    GmailConnector,
    GoogleCalendarConnector,
    McpServerConnector,
    RestApiConnector,
    SlackConnector,
)


class IntegrationRegistry:
    def __init__(self) -> None:
        self._connectors: dict[str, IntegrationConnector] = {}
        for c in [
            GitHubConnector(),
            GmailConnector(),
            GoogleCalendarConnector(),
            SlackConnector(),
            RestApiConnector(),
            ExternalDatabaseConnector(),
            McpServerConnector(),
        ]:
            self._connectors[c.name] = c

    def get(self, name: str) -> IntegrationConnector | None:
        return self._connectors.get(name)

    def list_all(self) -> list[IntegrationConnector]:
        return list(self._connectors.values())


integration_registry = IntegrationRegistry()
