"""Explicit escalation from direct APIs to browser and managed providers."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from urllib.parse import urlparse

from omni_scraper.pipelines.normalize import (
    ConnectorError,
    ScrapeResult,
    deduplicate_documents,
)
from omni_scraper.workflows.fast_path import FastPath
from omni_scraper.workflows.heavy_path import HeavyPath
from omni_scraper.workflows.standard_path import StandardPath


class EscalationOrchestrator:
    """Run fast, standard and heavy paths without bypassing access controls."""

    def __init__(
        self,
        *,
        sources: Iterable[str] | None = None,
        force_heavy: bool = False,
        allow_standard: bool = True,
        allow_heavy: bool = True,
    ) -> None:
        self.sources = tuple(sources or ("hackernews", "github", "arxiv", "techmeme", "rss"))
        self.force_heavy = force_heavy
        self.allow_standard = allow_standard
        self.allow_heavy = allow_heavy

    async def run(self, query: str, *, limit: int = 25) -> ScrapeResult:
        attempts: list[str] = []
        errors: list[ConnectorError] = []
        documents = []

        if not self.force_heavy:
            attempts.append("fast")
            fast = await FastPath(self.sources).run(query, limit=limit)
            documents.extend(fast.documents)
            errors.extend(fast.errors)

        if self.force_heavy or self._needs_escalation(documents, errors, query):
            if self.allow_standard and _is_url(query):
                attempts.append("standard")
                standard = await StandardPath().run(query, limit=limit)
                documents.extend(standard.documents)
                errors.extend(standard.errors)
            if self.allow_heavy:
                attempts.append("heavy")
                heavy = await HeavyPath().run(_heavy_query(query), limit=limit)
                documents.extend(heavy.documents)
                errors.extend(heavy.errors)

        return ScrapeResult(
            query=query,
            documents=deduplicate_documents(documents)[:limit],
            errors=errors,
            metadata={
                "attempts": attempts,
                "sources": list(self.sources),
                "policy": "official APIs/RSS plus authorized browser/provider access only",
            },
        )

    @staticmethod
    def _needs_escalation(documents: Sequence[object], errors: list[ConnectorError], query: str) -> bool:
        if not documents:
            return True
        if _is_url(query):
            return True
        return any(error.retryable or "403" in error.message or "429" in error.message for error in errors)


def _is_url(value: str) -> bool:
    candidate = value.removeprefix("standard:").removeprefix("brightdata:").strip()
    parsed = urlparse(candidate)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _heavy_query(value: str) -> str:
    if value.startswith(("brightdata:", "actor:")):
        return value
    return f"brightdata:{value}" if _is_url(value) else value