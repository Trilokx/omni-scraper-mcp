"""Stocktwits connector for public symbol sentiment streams."""

from __future__ import annotations

import re

from omni_scraper.connectors.base import BaseConnector, UnsupportedQuery
from omni_scraper.connectors.http import HttpClient
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document

SYMBOL_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9.\-]{0,14}$")


class StocktwitsConnector(BaseConnector):
    """Fetch a public Stocktwits symbol stream by ticker symbol."""

    name = "stocktwits"
    endpoint_template = "https://api.stocktwits.com/api/2/streams/symbol/{symbol}.json"

    def __init__(self, client: HttpClient | None = None) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        symbol = query.strip().upper()
        if not SYMBOL_PATTERN.fullmatch(symbol):
            raise UnsupportedQuery(
                "Stocktwits requires a ticker symbol such as AAPL or BTC.X; "
                f"received {query!r}"
            )
        payload = await self._client.get_json(self.endpoint_template.format(symbol=symbol))
        messages = payload.get("messages", []) if isinstance(payload, dict) else []
        documents: list[NormalizedDocument] = []
        for message in messages[:limit]:
            if not isinstance(message, dict):
                continue
            entities = message.get("entities") or {}
            sentiment = (entities.get("sentiment") or {}).get("basic") if isinstance(entities, dict) else None
            documents.append(
                normalize_document(
                    source=self.name,
                    record_id=str(message.get("id") or "") or None,
                    title=f"{symbol} message",
                    content=message.get("body") or "",
                    url=(message.get("user") or {}).get("official_url") or "",
                    timestamp=message.get("created_at"),
                    engagement=_metric(message, "likes", "total")
                    + _metric(message, "reshares", "reshared_count"),
                    sentiment_score=_sentiment_value(sentiment),
                    raw_metadata={
                        "symbol": symbol,
                        "sentiment": sentiment,
                        "user": (message.get("user") or {}).get("username"),
                    },
                )
            )
        return documents

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()


def _metric(message: dict[str, object], key: str, nested: str) -> float:
    value = message.get(key)
    if isinstance(value, dict):
        try:
            return float(value.get(nested) or 0)
        except (TypeError, ValueError):
            return 0.0
    return 0.0


def _sentiment_value(value: object) -> float | None:
    mapping = {"Bullish": 1.0, "Bearish": -1.0}
    return mapping.get(str(value)) if value is not None else None