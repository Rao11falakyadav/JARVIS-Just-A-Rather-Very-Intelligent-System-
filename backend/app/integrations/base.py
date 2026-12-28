"""Base protocol for modular enterprise integration connectors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class IntegrationConnector(ABC):
    name: str
    display_name: str
    category: str
    required_env_vars: list[str]
    capabilities: list[str]
    requires_approval_for_writes: bool = True

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True iff required environment variables are present (never reads hardcoded secrets)."""

    @abstractmethod
    async def health_check(self) -> dict[str, Any]:
        """Run a real non-destructive connectivity check; never fake success."""

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "display_name": self.display_name,
            "category": self.category,
            "required_env_vars": self.required_env_vars,
            "capabilities": self.capabilities,
            "configured": self.is_configured(),
            "requires_approval_for_writes": self.requires_approval_for_writes,
        }
