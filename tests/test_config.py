"""Config files must be valid JSON and the keyless RSS source must work offline."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from omni_scraper.connectors.registry import CONNECTOR_FACTORIES, available_sources
from omni_scraper.connectors.rss_engine import RSSConnector

CONFIG_DIR = Path(__file__).resolve().parents[1] / "omni_scraper" / "config"

RSS_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Example feed</title>
<item><title>Open source MCP server released</title>
<link>https://example.invalid/mcp</link><guid>mcp-1</guid>
<description>A new local MCP server for research agents.</description>
<pubDate>Mon, 01 Jan 2024 10:00:00 GMT</pubDate></item>
<item><title>Unrelated gardening tips</title>
<link>https://example.invalid/garden</link><guid>garden-1</guid>
<description>Tomatoes.</description>
<pubDate>Mon, 01 Jan 2024 11:00:00 GMT</pubDate></item>
</channel></rss>"""


@pytest.mark.parametrize("path", sorted(CONFIG_DIR.glob("*.json")), ids=lambda p: p.name)
def test_config_json_is_valid(path: Path) -> None:
    assert isinstance(json.loads(path.read_text(encoding="utf-8")), dict)


class FakeClient:
    def __init__(self) -> None:
        self.urls: list[str] = []

    async def get_text(self, url: str, **_: object) -> str:
        self.urls.append(url)
        return RSS_SAMPLE

    async def close(self) -> None:  # pragma: no cover - not owned by the connector
        return None


@pytest.mark.asyncio
async def test_rss_connector_reads_default_config_with_mocked_feed() -> None:
    client = FakeClient()
    connector = RSSConnector(client=client)  # type: ignore[arg-type]

    documents = await connector.fetch("MCP server", limit=5)

    assert client.urls, "default config should list at least one feed"
    assert documents
    assert all("mcp" in document.title.casefold() for document in documents)
    assert documents[0].source == "rss"


@pytest.mark.asyncio
async def test_rss_connector_survives_a_failing_feed(tmp_path: Path) -> None:
    config = tmp_path / "rules.json"
    config.write_text(json.dumps({"rss_feeds": {"broken": "https://example.invalid/x"}}), encoding="utf-8")

    class Failing(FakeClient):
        async def get_text(self, url: str, **_: object) -> str:
            raise RuntimeError("boom")

    connector = RSSConnector(client=Failing(), config_path=config)  # type: ignore[arg-type]

    assert await connector.fetch("anything") == []


def test_registry_contains_only_generic_sources() -> None:
    assert set(available_sources()) == {
        "hackernews",
        "polymarket",
        "polymarket_markets",
        "github",
        "arxiv",
        "techmeme",
        "stocktwits",
        "scrape_creators",
        "apify",
        "brightdata",
        "rss",
        "last30days",
    }
    assert len(CONNECTOR_FACTORIES) == 12


def test_feed_file_resolution_order(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from omni_scraper.connectors.rss_engine import default_feed_file
    from omni_scraper.paths import CONFIG_DIR, user_config_dir

    monkeypatch.delenv("OMNI_RSS_FEEDS_FILE", raising=False)
    assert default_feed_file() == CONFIG_DIR / "routing_rules.json"

    user_file = user_config_dir() / "routing_rules.json"
    user_file.parent.mkdir(parents=True)
    user_file.write_text("{}", encoding="utf-8")
    assert default_feed_file() == user_file

    explicit = tmp_path / "feeds.json"
    monkeypatch.setenv("OMNI_RSS_FEEDS_FILE", str(explicit))
    assert default_feed_file() == explicit
