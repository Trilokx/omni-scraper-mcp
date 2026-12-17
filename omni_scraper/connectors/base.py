"""Shared connector contracts."""

from __future__ import annotations

from abc import ABC, abstractmethod

from omni_scraper.pipelines.normalize import NormalizedDocument


class BaseConnector(ABC):
    """Async connector interface used by every workflow path."""

    name: str

    @abstractmethod
    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        """Fetch and normalize records for a query."""

    async def close(self) -> None:
        """Release connector resources."""


class UnsupportedQuery(ValueError):
    """Raised when a connector cannot represent the supplied query."""