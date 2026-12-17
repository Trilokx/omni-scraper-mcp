"""Level 1 workflow: direct public APIs, RSS and low-overhead HTTP."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable

from omni_scraper.connectors.base import BaseConnector
from omni_scraper.connectors.registry import build_connector
from omni_scraper.pipelines.normalize import (
    ConnectorError,
    NormalizedDocument,
    ScrapeResult,
    deduplicate_documents,
)


class FastPath:
    """Query supported public connectors concurrently."""

    def __init__(self, sources: Iterable[str]) -> None:
        self.sources = tuple(dict.fromkeys(source.strip().casefold() for source in sources if source.strip()))

    async def run(self, query: str, *, limit: int = 25) -> ScrapeResult:
        connectors: list[tuple[str, BaseConnector]] = []
        errors: list[ConnectorError] = []
        for source in self.sources:
            try:
                connectors.append((source, build_connector(source)))
            except ValueError as exc:
                errors.append(ConnectorError(source=source, message=str(exc)))

        async def run_one(source: str, connector: BaseConnector) -> list[NormalizedDocument] | ConnectorError:
            try:
                return await connector.fetch(query, limit)
            except Exception as exc:  # noqa: BLE001 - connector boundary isolates failures
                return ConnectorError(
                    source=source,
                    message=str(exc),
                    retryable=_is_retryable(exc),
                )

        results = await asyncio.gather(
            *(run_one(source, connector) for source, connector in connectors)
        )
        documents: list[NormalizedDocument] = []
        for result in results:
            if isinstance(result, ConnectorError):
                errors.append(result)
            else:
                documents.extend(result)
        await asyncio.gather(*(connector.close() for _, connector in connectors), return_exceptions=True)
        return ScrapeResult(
            query=query,
            documents=deduplicate_documents(documents)[: limit * max(len(self.sources), 1)],
            errors=errors,
            metadata={"workflow": "fast", "sources": list(self.sources)},
        )


def _is_retryable(exc: Exception) -> bool:
    status_code = getattr(exc, "status_code", None)
    return bool(getattr(exc, "retryable", False) or status_code in {403, 408, 429, 500, 502, 503, 504})