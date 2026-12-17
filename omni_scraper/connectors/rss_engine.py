"""Generic RSS connector for the feeds listed in the feed file (see docs/CONFIGURATION.md)."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

import feedparser

from omni_scraper.connectors.base import BaseConnector
from omni_scraper.connectors.http import HttpClient
from omni_scraper.paths import CONFIG_DIR, user_config_dir
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document


class RSSConnector(BaseConnector):
    """Fetch configured RSS feeds and filter entries by query terms."""

    name = "rss"

    def __init__(
        self,
        client: HttpClient | None = None,
        *,
        config_path: str | Path | None = None,
    ) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None
        self.config_path = Path(config_path) if config_path else default_feed_file()

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        feeds = _load_feeds(self.config_path)
        terms = [term.casefold() for term in query.split() if term.strip()]
        documents: list[NormalizedDocument] = []
        for feed_name, feed_url in feeds.items():
            try:
                raw = await self._client.get_text(feed_url)
                parsed = await asyncio.to_thread(feedparser.parse, raw)
            except Exception:  # noqa: BLE001, S112 - one feed must not block the batch
                continue
            for entry in parsed.entries:
                title = str(entry.get("title") or "")
                summary = str(entry.get("summary") or entry.get("description") or "")
                haystack = f"{title}\n{summary}".casefold()
                if terms and not all(term in haystack for term in terms):
                    continue
                documents.append(
                    normalize_document(
                        source=self.name,
                        record_id=entry.get("id") or entry.get("guid"),
                        title=title,
                        content=summary,
                        url=entry.get("link") or "",
                        timestamp=entry.get("published") or entry.get("updated"),
                        raw_metadata={"feed": feed_name, "feed_url": feed_url},
                    )
                )
                if len(documents) >= limit:
                    return documents
        return documents

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()


def default_feed_file() -> Path:
    """Feed list location: ``OMNI_RSS_FEEDS_FILE``, else a user override, else the bundled default."""

    override = os.getenv("OMNI_RSS_FEEDS_FILE")
    if override:
        return Path(override).expanduser()
    user_file = user_config_dir() / "routing_rules.json"
    return user_file if user_file.is_file() else CONFIG_DIR / "routing_rules.json"


def _load_feeds(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    feeds = payload.get("rss_feeds", {})
    return {str(name): str(url) for name, url in feeds.items() if url}