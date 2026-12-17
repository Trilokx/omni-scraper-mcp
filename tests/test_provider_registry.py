import json

from omni_scraper.pipelines.provider_gateway import ProviderGateway
from omni_scraper.pipelines.provider_registry import load_provider_registry


def test_provider_registry_lists_upstreams() -> None:
    registry = load_provider_registry()

    assert {"brightdata", "apify", "scrapecreators", "last30days", "openrouter", "typesafe"} <= set(registry.names())


def test_manifest_has_no_affiliate_metadata() -> None:
    manifest = load_provider_registry().manifest()

    assert "affiliate" not in json.dumps(manifest).lower()


def test_last30days_provider_tools_are_static() -> None:
    import asyncio

    payload = asyncio.run(ProviderGateway().list_tools("last30days"))

    assert {tool["name"] for tool in payload["tools"]} == {"research", "preflight"}