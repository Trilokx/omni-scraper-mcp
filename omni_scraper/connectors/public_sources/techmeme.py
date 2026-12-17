"""Techmeme connector for editorial technology news."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import feedparser

from omni_scraper.connectors.base import BaseConnector
from omni_scraper.connectors.http import HttpClient
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document


class TechmemeConnector(BaseConnector):
    """Read Techmeme's public feed and filter it by query terms."""

    name = "techmeme"
    endpoint = "https://www.techmeme.com/feed.xml"

    def __init__(self, client: HttpClient | None = None) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        raw = await self._client.get_text(self.endpoint)
        feed = await asyncio.to_thread(feedparser.parse, raw)
        terms = [term.casefold() for term in query.split() if term.strip()]
        documents: list[NormalizedDocument] = []
        for entry in feed.entries:
            title = str(entry.get("title") or "")
            summary = str(entry.get("summary") or entry.get("description") or "")
            haystack = f"{title}\n{summary}".casefold()
            if terms and not all(term in haystack for term in terms):
                continue
            published = entry.get("published") or entry.get("updated")
            documents.append(
                normalize_document(
                    source=self.name,
                    record_id=entry.get("id") or entry.get("guid"),
                    title=title,
                    content=summary,
                    url=entry.get("link") or "",
                    timestamp=published or datetime.now(tz=UTC),
                    raw_metadata={"author": entry.get("author")},
                )
            )
            if len(documents) >= limit:
                break
        return documents

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()