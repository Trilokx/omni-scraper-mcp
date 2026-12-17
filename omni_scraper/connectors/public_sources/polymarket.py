"""Polymarket connector for active prediction markets."""

from __future__ import annotations

import json
from typing import Any

from omni_scraper.connectors.base import BaseConnector
from omni_scraper.connectors.http import HttpClient
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document


class PolymarketConnector(BaseConnector):
    """Fetch active Polymarket markets matching a query."""

    name = "polymarket"
    endpoint = "https://gamma-api.polymarket.com/markets"

    def __init__(self, client: HttpClient | None = None) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        payload = await self._client.get_json(
            self.endpoint,
            params={
                "search": query,
                "active": "true",
                "closed": "false",
                "limit": min(max(limit, 1), 100),
            },
        )
        markets = payload if isinstance(payload, list) else payload.get("data", [])
        documents: list[NormalizedDocument] = []
        for market in markets:
            if not isinstance(market, dict):
                continue
            slug = str(market.get("slug") or market.get("id") or "")
            outcomes = _json_list(market.get("outcomes"))
            prices = _json_list(market.get("outcomePrices"))
            odds = ", ".join(
                f"{name}: {price}"
                for name, price in zip(outcomes, prices, strict=False)
            )
            documents.append(
                normalize_document(
                    source=self.name,
                    record_id=str(market.get("id") or slug or "") or None,
                    title=market.get("question") or market.get("title"),
                    content="\n\n".join(
                        part
                        for part in (
                            str(market.get("description") or "").strip(),
                            f"Odds: {odds}" if odds else "",
                        )
                        if part
                    ),
                    url=f"https://polymarket.com/event/{slug}" if slug else "",
                    timestamp=market.get("updatedAt")
                    or market.get("endDate")
                    or market.get("createdAt"),
                    engagement=market.get("volumeNum")
                    or market.get("volume")
                    or market.get("liquidityNum")
                    or 0,
                    raw_metadata={
                        "outcomes": outcomes,
                        "outcome_prices": prices,
                        "liquidity": market.get("liquidity"),
                        "active": market.get("active"),
                    },
                )
            )
        return documents

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()


def _json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return [part.strip() for part in value.split(",") if part.strip()]
        return parsed if isinstance(parsed, list) else []
    return []