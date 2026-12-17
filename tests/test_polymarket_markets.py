import asyncio
from typing import cast

from omni_scraper.connectors.http import HttpClient
from omni_scraper.connectors.polymarket_markets import (
    PolymarketMarketsConnector,
    market_metrics,
    parse_query,
    select_markets,
    to_document,
)

MOVING = {
    "id": "1",
    "question": "Will Bitcoin reach $100,000 by December 31, 2026?",
    "slug": "btc-100k",
    "outcomes": '["Yes", "No"]',
    "outcomePrices": '["0.43", "0.57"]',
    "oneDayPriceChange": "0.16",
    "oneHourPriceChange": "0.01",
    "liquidityNum": 47943,
    "volume24hr": 51954,
    "spread": 0.01,
    "active": True,
    "closed": False,
    "endDate": "2026-12-31T23:59:59Z",
}
QUIET = {
    "id": "2",
    "question": "Will the US confirm that aliens exist before 2027?",
    "slug": "aliens",
    "outcomes": '["Yes", "No"]',
    "outcomePrices": '["0.02", "0.98"]',
    "oneDayPriceChange": "0.001",
    "liquidityNum": 828570,
    "volume24hr": 344954,
    "active": True,
    "closed": False,
}
CLOSED = {"id": "3", "question": "Closed test market", "slug": "closed", "closed": True, "active": False}


def test_parse_query_directives() -> None:
    assert parse_query("theme:crypto min_liquidity:20000 min_volume:5000 movers") == (
        "crypto",
        20000.0,
        5000.0,
        "",
    )
    assert parse_query("bitcoin price") == (None, 0.0, 0.0, "bitcoin price")


def test_market_metrics_extracts_numbers() -> None:
    metrics = market_metrics(MOVING)

    assert metrics["theme"] == "crypto"
    assert metrics["yes_price"] == 0.43
    assert metrics["change_24h"] == 16.0
    assert metrics["change_1h"] == 1.0
    assert metrics["liquidity"] == 47943.0
    assert metrics["move_score"] > 10


def test_select_markets_filters_and_ranks() -> None:
    crypto = select_markets([MOVING, QUIET, CLOSED], theme="crypto", min_liquidity=20000, limit=5)
    assert [market["id"] for market in crypto] == ["1"]

    ranked = select_markets([QUIET, MOVING], limit=5)
    assert [market["id"] for market in ranked] == ["1", "2"]


def test_to_document_keeps_numeric_metadata() -> None:
    document = to_document(MOVING)

    assert document.source == "polymarket_markets"
    assert document.url == "https://polymarket.com/event/btc-100k"
    assert document.raw_metadata["change_24h"] == 16.0
    assert document.metrics.engagement == 51954.0
    assert "liquidity" in document.content


def test_connector_exposes_source_name() -> None:
    connector = PolymarketMarketsConnector()

    assert connector.name == "polymarket_markets"

class _StubClient:
    """Minimal async client that serves prepared pages by offset."""

    def __init__(self, pages: list[list[dict]]) -> None:
        self.pages = pages
        self.calls = 0

    async def get_json(self, url: str, params: dict | None = None, **kwargs: object) -> list[dict]:
        offset = int((params or {}).get("offset", 0))
        index = offset // 100
        self.calls += 1
        return self.pages[index] if index < len(self.pages) else []


def test_connector_paginates_until_enough_matches() -> None:
    politics = [
        {"id": f"p{i}", "question": f"Will candidate {i} win the election?", "slug": f"pol-{i}",
         "active": True, "closed": False, "liquidityNum": 50000, "volume24hr": 5000}
        for i in range(100)
    ]
    crypto = [
        {**MOVING, "id": f"c{i}", "slug": f"btc-{i}", "question": f"Will Bitcoin reach ${100000 + i}?"}
        for i in range(4)
    ]
    stub = _StubClient([politics, politics, politics, crypto])
    connector = PolymarketMarketsConnector(client=cast(HttpClient, stub))

    documents = asyncio.run(connector.fetch("theme:crypto min_liquidity:20000 min_volume:2000", limit=3))

    assert len(documents) == 3
    assert stub.calls == 4
    assert all(doc.raw_metadata["theme"] == "crypto" for doc in documents)