import asyncio

from omni_scraper import mcp_server


def test_central_mcp_exposes_provider_tools() -> None:
    names = {tool.name for tool in asyncio.run(mcp_server.list_tools())}

    assert {
        "run_omni_scraper",
        "run_last30days",
        "last30days_status",
        "list_provider_capabilities",
        "list_provider_tools",
        "call_provider_tool",
        "check_provider_drift",
        "list_omni_sources",
        "scrapecreators_search",
        "run_apify_actor",
        "brightdata_search",
        "brightdata_scrape",
        "evaluate_jev",
        "check_omni_providers",
    } == names


def test_list_omni_sources_works_without_credentials() -> None:
    result = asyncio.run(mcp_server.call_tool("list_omni_sources", {}))

    sources = __import__("json").loads(result[0].text)["sources"]
    assert {"hackernews", "arxiv", "github", "rss"} <= set(sources)
