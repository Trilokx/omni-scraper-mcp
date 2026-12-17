"""Bright Data adapters for authenticated MCP and Web Unlocker proxy access."""

from __future__ import annotations

import json
import re
from types import TracebackType
from typing import Any
from urllib.parse import urlparse

import httpx

from omni_scraper.connectors.base import BaseConnector, UnsupportedQuery
from omni_scraper.connectors.http import HttpRequestError, get_settings, redact
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document

UNTRUSTED_BLOCK = re.compile(
    r"=====UNTRUSTED_[^_]+_BEGIN=====\s*(.*?)\s*=====UNTRUSTED_[^_]+_END=====",
    re.DOTALL,
)


class BrightDataConnector(BaseConnector):
    """Use Bright Data MCP when configured and fall back to Web Unlocker proxy."""

    name = "brightdata"
    proxy_host = "brd.superproxy.io"
    proxy_port = 33335

    async def list_mcp_tools(self) -> list[dict[str, Any]]:
        """Return the tool catalog exposed by the configured Bright Data MCP."""

        settings = get_settings()
        if not settings.brightdata_mcp_url:
            return []
        async with _mcp_session(settings.brightdata_mcp_url, settings.http_timeout) as session:
            tools = await session.list_tools()
            return [
                {
                    "name": tool.name,
                    "description": tool.description or "",
                    "input_schema": tool.inputSchema,
                }
                for tool in tools.tools
            ]

    async def call_mcp_tool(self, name: str, arguments: dict[str, Any]) -> str:
        """Call one Bright Data MCP tool and return its text payload as untrusted data."""

        settings = get_settings()
        if not settings.brightdata_mcp_url:
            raise UnsupportedQuery("BRIGHTDATA_MCP_URL is not configured")
        async with _mcp_session(settings.brightdata_mcp_url, settings.http_timeout) as session:
            result = await session.call_tool(name, arguments)
            if result.isError:
                raise HttpRequestError(f"Bright Data MCP tool {name} returned an error")
            return _mcp_text(result.content)

    async def search(
        self,
        query: str,
        *,
        engine: str = "google",
        geo_location: str | None = None,
        limit: int = 25,
    ) -> list[NormalizedDocument]:
        """Run a Bright Data search and normalize the returned results."""

        arguments: dict[str, Any] = {"query": query, "engine": engine}
        if geo_location:
            arguments["geo_location"] = geo_location
        text = _unwrap_untrusted(await self.call_mcp_tool("search_engine", arguments))
        results = _search_results(text)
        return [
            normalize_document(
                source="brightdata:search",
                title=item.get("title") or item.get("name") or query,
                content=item.get("description") or item.get("snippet") or "",
                url=item.get("link") or item.get("url") or "",
                raw_metadata={"engine": engine, "query": query, "provider": "brightdata"},
            )
            for item in results[:limit]
            if isinstance(item, dict)
        ]

    async def scrape_as_markdown(self, url: str) -> str:
        """Scrape a public URL through the authenticated Bright Data MCP."""

        text = await self.call_mcp_tool("scrape_as_markdown", {"url": url})
        return _unwrap_untrusted(text)

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        """Fetch a URL or run a provider-managed search."""

        candidate = query.removeprefix("brightdata:").strip()
        settings = get_settings()
        parsed = urlparse(candidate)
        if parsed.scheme in {"http", "https"} and parsed.netloc:
            if settings.brightdata_mcp_url:
                markdown = await self.scrape_as_markdown(candidate)
                return [
                    normalize_document(
                        source="brightdata:mcp",
                        title=candidate,
                        content=markdown,
                        url=candidate,
                        raw_metadata={"provider": "brightdata", "transport": "mcp"},
                    )
                ]
            return await self._proxy_fetch(candidate)
        if settings.brightdata_mcp_url:
            return await self.search(candidate, limit=limit)
        raise UnsupportedQuery(
            "Bright Data requires BRIGHTDATA_MCP_URL or proxy credentials to retrieve data"
        )

    async def verify_access(self) -> dict[str, Any]:
        """Verify the MCP token by requesting the provider tool catalog."""

        tools = await self.list_mcp_tools()
        if not tools:
            raise UnsupportedQuery("BRIGHTDATA_MCP_URL is not configured")
        return {"transport": "mcp", "tools": [tool["name"] for tool in tools]}

    async def _proxy_fetch(self, url: str) -> list[NormalizedDocument]:
        settings = get_settings()
        if not settings.brightdata_username or not settings.brightdata_password:
            raise UnsupportedQuery("Bright Data proxy credentials are not configured")
        proxy = (
            f"http://{settings.brightdata_username}:{settings.brightdata_password}"
            f"@{self.proxy_host}:{self.proxy_port}"
        )
        headers = {
            "User-Agent": settings.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        }
        try:
            async with httpx.AsyncClient(proxy=proxy, timeout=settings.http_timeout, follow_redirects=True) as client:
                response = await client.get(url, headers=headers)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise HttpRequestError(f"Bright Data retrieval failed for {redact(url)}: {redact(exc)}") from None
        title, text = _extract_text(response.text, response.headers.get("content-type", ""))
        return [
            normalize_document(
                source=self.name,
                title=title or url,
                content=text,
                url=url,
                raw_metadata={"content_type": response.headers.get("content-type"), "transport": "proxy"},
            )
        ]

    async def close(self) -> None:
        return None


class _MCPSession:
    """Small context manager wrapper around the MCP streamable HTTP client."""

    def __init__(self, url: str, timeout: float) -> None:
        self.url = url
        self.timeout = timeout
        self._context: Any = None
        self._session_context: Any = None
        self.session: Any = None

    async def __aenter__(self) -> Any:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client

        self._context = streamablehttp_client(
            self.url,
            timeout=self.timeout,
            sse_read_timeout=max(self.timeout, 180),
        )
        read_stream, write_stream, _ = await self._context.__aenter__()
        self._session_context = ClientSession(read_stream, write_stream)
        self.session = await self._session_context.__aenter__()
        await self.session.initialize()
        return self.session

    async def __aexit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None) -> None:
        if self._session_context is not None:
            await self._session_context.__aexit__(exc_type, exc, tb)
        if self._context is not None:
            await self._context.__aexit__(exc_type, exc, tb)


def _mcp_session(url: str, timeout: float) -> _MCPSession:
    return _MCPSession(url, timeout)


def _mcp_text(content: list[Any]) -> str:
    return "\n".join(
        str(getattr(item, "text", ""))
        for item in content
        if getattr(item, "type", "") == "text" and getattr(item, "text", "")
    )


def _unwrap_untrusted(text: str) -> str:
    match = UNTRUSTED_BLOCK.search(text)
    return match.group(1).strip() if match else text.strip()


def _search_results(text: str) -> list[dict[str, Any]]:
    candidate = text.strip()
    if not candidate:
        return []
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start >= 0 and end > start:
        try:
            payload = json.loads(candidate[start : end + 1])
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            for key in ("organic", "results", "items"):
                value = payload.get(key)
                if isinstance(value, list):
                    return [item for item in value if isinstance(item, dict)]
    return _markdown_results(candidate)


def _markdown_results(text: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    current: dict[str, Any] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("Title:"):
            if current:
                results.append(current)
            current = {"title": line.removeprefix("Title:").strip()}
        elif line.startswith("URL:"):
            current["url"] = line.removeprefix("URL:").strip()
        elif line.startswith("Description:"):
            current["description"] = line.removeprefix("Description:").strip()
    if current:
        results.append(current)
    return results


def _extract_text(body: str, content_type: str) -> tuple[str, str]:
    if "json" in content_type.lower():
        return "JSON response", body
    try:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(body, "lxml")
        for node in soup(["script", "style", "noscript"]):
            node.decompose()
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        text = soup.get_text("\n", strip=True)
        return title, text
    except Exception:  # noqa: BLE001 - parser fallback must preserve raw response
        return "", body
