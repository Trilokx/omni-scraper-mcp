"""Connector registry used by CLI, workflows and MCP tools."""

from __future__ import annotations

from omni_scraper.connectors.apify_adapter import ApifyConnector
from omni_scraper.connectors.base import BaseConnector
from omni_scraper.connectors.brightdata_adapter import BrightDataConnector
from omni_scraper.connectors.polymarket_markets import PolymarketMarketsConnector
from omni_scraper.connectors.public_sources.arxiv import ArxivConnector
from omni_scraper.connectors.public_sources.github_api import GitHubConnector
from omni_scraper.connectors.public_sources.hacker_news import HackerNewsConnector
from omni_scraper.connectors.public_sources.polymarket import PolymarketConnector
from omni_scraper.connectors.public_sources.runner import Last30DaysConnector
from omni_scraper.connectors.public_sources.scrape_creators import (
    ScrapeCreatorsConnector,
)
from omni_scraper.connectors.public_sources.stocktwits import StocktwitsConnector
from omni_scraper.connectors.public_sources.techmeme import TechmemeConnector
from omni_scraper.connectors.rss_engine import RSSConnector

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
