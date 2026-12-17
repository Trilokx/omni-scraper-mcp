"""Hacker News connector using the public Algolia API."""

from __future__ import annotations

from typing import Any

from omni_scraper.connectors.base import BaseConnector
from omni_scraper.connectors.http import HttpClient
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document


class HackerNewsConnector(BaseConnector):
    """Search Hacker News stories and comments through Algolia."""

    name = "hackernews"
    endpoint = "https://hn.algolia.com/api/v1/search"

    def __init__(self, client: HttpClient | None = None) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        payload = await self._client.get_json(
            self.endpoint,
            params={
                "query": query,
                "tags": "story",
                "hitsPerPage": min(max(limit, 1), 100),
                "restrictSearchableAttributes": "title,story_text,url",
            },
        )
        hits = payload.get("hits", []) if isinstance(payload, dict) else []
        documents: list[NormalizedDocument] = []
        for hit in hits:
            if not isinstance(hit, dict):
                continue
            comments = _number(hit.get("num_comments"))
            points = _number(hit.get("points"))
            object_id = str(hit.get("objectID") or "")
            documents.append(
                normalize_document(
                    source=self.name,
                    record_id=object_id or None,
                    title=hit.get("title") or hit.get("story_title"),
                    content=hit.get("story_text") or hit.get("comment_text") or "",
                    url=hit.get("url")
                    or (f"https://news.ycombinator.com/item?id={object_id}" if object_id else ""),
                    timestamp=hit.get("created_at_i") or hit.get("created_at"),
                    engagement=points + (comments * 2),
                    raw_metadata={
                        "author": hit.get("author"),
                        "points": points,
                        "comments": comments,
                        "tags": hit.get("_tags", []),
                    },
                )
            )
        return documents

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()


def _number(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0