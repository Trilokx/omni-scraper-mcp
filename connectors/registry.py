"""Connector registry used by CLI, workflows and MCP tools."""

from __future__ import annotations

from connectors.apify_adapter import ApifyConnector
from connectors.base import BaseConnector
from connectors.brightdata_adapter import BrightDataConnector
from connectors.last30days_engine.arxiv import ArxivConnector
from connectors.last30days_engine.github_api import GitHubConnector
from connectors.last30days_engine.hacker_news import HackerNewsConnector
from connectors.last30days_engine.polymarket import PolymarketConnector
from connectors.last30days_engine.runner import Last30DaysConnector
from connectors.last30days_engine.scrape_creators import ScrapeCreatorsConnector
from connectors.last30days_engine.stocktwits import StocktwitsConnector
from connectors.last30days_engine.techmeme import TechmemeConnector
from connectors.polymarket_markets import PolymarketMarketsConnector
from connectors.rss_engine import RSSConnector

CONNECTOR_FACTORIES = {
    "hackernews": HackerNewsConnector,
    "polymarket": PolymarketConnector,
    "polymarket_markets": PolymarketMarketsConnector,
    "github": GitHubConnector,
    "arxiv": ArxivConnector,
    "techmeme": TechmemeConnector,
    "stocktwits": StocktwitsConnector,
    "scrape_creators": ScrapeCreatorsConnector,
    "apify": ApifyConnector,
    "brightdata": BrightDataConnector,
    "rss": RSSConnector,
    "last30days": Last30DaysConnector,
}


def build_connector(source: str) -> BaseConnector:
    """Build a connector by public source name."""

    normalized = source.strip().casefold()
    try:
        factory = CONNECTOR_FACTORIES[normalized]
    except KeyError as exc:
        raise ValueError(f"Unknown source: {source}") from exc
    return factory()


def available_sources() -> list[str]:
    """Return connector names in deterministic order."""

    return list(CONNECTOR_FACTORIES)
