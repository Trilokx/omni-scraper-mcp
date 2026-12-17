"""The keyless sources (Hacker News, arXiv, GitHub) against mocked HTTP: no key, no network."""

from __future__ import annotations

import httpx
import pytest

from omni_scraper.connectors.public_sources.arxiv import ArxivConnector
from omni_scraper.connectors.public_sources.github_api import GitHubConnector
from omni_scraper.connectors.public_sources.hacker_news import HackerNewsConnector
from tests.conftest import make_client

ARXIV_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2401.00001v1</id>
    <title>Model Context Protocol for
      research agents</title>
    <summary>We study tool use.</summary>
    <published>2024-01-02T03:04:05Z</published>
    <author><name>Test Author</name></author>
    <category term="cs.AI"/>
  </entry>
</feed>"""


@pytest.mark.asyncio
async def test_hacker_news_maps_hits() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "hits": [
                    {
                        "objectID": "42",
                        "title": "Show HN: a local MCP server",
                        "url": "https://example.invalid/post",
                        "points": 10,
                        "num_comments": 3,
                        "created_at_i": 1_700_000_000,
                        "author": "someone",
                    },
                    "not-a-dict",
                ]
            },
        )

    connector = HackerNewsConnector(client=make_client(handler))
    documents = await connector.fetch("mcp", limit=5)

    assert [d.source for d in documents] == ["hackernews"]
    assert documents[0].title == "Show HN: a local MCP server"
    assert documents[0].metrics.engagement == 16
    assert seen[0].url.params["query"] == "mcp"
    assert "authorization" not in seen[0].headers


@pytest.mark.asyncio
async def test_arxiv_parses_atom() -> None:
    connector = ArxivConnector(client=make_client(lambda request: httpx.Response(200, text=ARXIV_ATOM)))

    documents = await connector.fetch("model context protocol", limit=3)

    assert len(documents) == 1
    assert documents[0].title == "Model Context Protocol for research agents"
    assert documents[0].raw_metadata["authors"] == ["Test Author"]
    assert documents[0].id


@pytest.mark.asyncio
async def test_github_combines_repositories_and_pull_requests() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search/repositories"):
            return httpx.Response(
                200,
                json={"items": [{"id": 1, "full_name": "example/mcp", "html_url": "https://example.invalid/r", "updated_at": "2024-01-01T00:00:00Z", "stargazers_count": 5, "forks_count": 1}]},
            )
        return httpx.Response(
            200,
            json={"items": [{"id": 2, "number": 7, "title": "Add MCP", "html_url": "https://example.invalid/p", "updated_at": "2024-01-02T00:00:00Z", "comments": 2}]},
        )

    connector = GitHubConnector(client=make_client(handler))
    documents = await connector.fetch("mcp", limit=4)

    kinds = {d.raw_metadata["kind"] for d in documents}
    assert kinds == {"repository", "pull_request"}


@pytest.mark.asyncio
async def test_github_survives_one_failing_endpoint() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search/issues"):
            return httpx.Response(422)
        return httpx.Response(200, json={"items": [{"id": 1, "full_name": "example/mcp", "updated_at": "2024-01-01T00:00:00Z"}]})

    documents = await GitHubConnector(client=make_client(handler)).fetch("mcp", limit=4)

    assert [d.title for d in documents] == ["example/mcp"]
