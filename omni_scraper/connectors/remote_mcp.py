"""Generic Streamable HTTP MCP client for provider passthrough tools."""

from __future__ import annotations

from types import TracebackType
from typing import Any

from omni_scraper.connectors.http import HttpRequestError, redact


class RemoteMCPClient:
    """Call a remote MCP server through the official MCP Python SDK."""

    def __init__(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.url = url
        self.headers = headers or {}
        self.timeout = timeout

    async def list_tools(self) -> list[dict[str, Any]]:
        """Return the remote tool catalog as JSON-compatible dictionaries."""

        async with self._session() as session:
            result = await session.list_tools()
            return [
                {
                    "name": tool.name,
                    "description": tool.description or "",
                    "input_schema": tool.inputSchema,
                }
                for tool in result.tools
            ]

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call one remote MCP tool and return its content as untrusted data."""

        async with self._session() as session:
            result = await session.call_tool(name, arguments or {})
            return {
                "is_error": bool(result.isError),
                "content": [_content_to_json(item) for item in result.content],
                "structured_content": getattr(result, "structuredContent", None),
            }

    def _session(self) -> _RemoteMCPSession:
        return _RemoteMCPSession(self.url, self.headers, self.timeout)


class _RemoteMCPSession:
    """Minimal async context manager around one MCP streamable HTTP session."""

    def __init__(self, url: str, headers: dict[str, str], timeout: float) -> None:
        self.url = url
        self.headers = headers
        self.timeout = timeout
        self._transport_context: Any = None
        self._session_context: Any = None
        self.session: Any = None

    async def __aenter__(self) -> Any:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client

        try:
            self._transport_context = streamablehttp_client(
                self.url,
                headers=self.headers,
                timeout=self.timeout,
                sse_read_timeout=max(self.timeout, 180),
            )
            read_stream, write_stream, _ = await self._transport_context.__aenter__()
            self._session_context = ClientSession(read_stream, write_stream)
            self.session = await self._session_context.__aenter__()
            await self.session.initialize()
            return self.session
        except Exception as exc:  # noqa: BLE001 - transport boundary, message is redacted
            raise HttpRequestError(
                f"Remote MCP connection failed for {redact(self.url)}: {redact(exc)}"
            ) from None

    async def __aexit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None) -> None:
        if self._session_context is not None:
            await self._session_context.__aexit__(exc_type, exc, tb)
        if self._transport_context is not None:
            await self._transport_context.__aexit__(exc_type, exc, tb)


def _content_to_json(content: Any) -> dict[str, Any]:
    if hasattr(content, "model_dump"):
        return content.model_dump(mode="json")
    if isinstance(content, dict):
        return content
    return {"type": "text", "text": str(content)}
