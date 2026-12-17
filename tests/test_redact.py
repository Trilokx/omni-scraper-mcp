"""Token redaction: URLs, headers, error messages and MCP output."""

from __future__ import annotations

import json

import httpx
import pytest

from omni_scraper import mcp_server
from omni_scraper.connectors import http as http_module
from omni_scraper.connectors.http import (
    REDACTED,
    HttpRequestError,
    redact,
    redact_headers,
)
from tests.conftest import SYNTHETIC_TOKEN, make_client


def test_redacts_token_query_parameter() -> None:
    url = f"https://mcp.example.invalid/mcp?token={SYNTHETIC_TOKEN}&format=json"

    out = redact(url)

    assert SYNTHETIC_TOKEN not in out
    assert out == f"https://mcp.example.invalid/mcp?token={REDACTED}&format=json"


@pytest.mark.parametrize("param", ["api_key", "apikey", "access_token", "client_secret", "password", "sig"])
def test_redacts_common_secret_parameter_names(param: str) -> None:
    out = redact(f"https://example.invalid/x?a=1&{param}={SYNTHETIC_TOKEN}")

    assert SYNTHETIC_TOKEN not in out
    assert "a=1" in out


def test_keeps_harmless_parameters() -> None:
    url = "https://example.invalid/search?q=mcp&limit=5"

    assert redact(url) == url


def test_redacts_url_credentials_and_bearer_values() -> None:
    out = redact(f"proxy http://user:{SYNTHETIC_TOKEN}@host.invalid:22225 and Bearer {SYNTHETIC_TOKEN}")

    assert SYNTHETIC_TOKEN not in out
    assert "user:" in out


def test_redacts_header_lines() -> None:
    out = redact(f"Authorization: Bearer {SYNTHETIC_TOKEN}\nX-Api-Key: {SYNTHETIC_TOKEN}\nAccept: text/html")

    assert SYNTHETIC_TOKEN not in out
    assert "Accept: text/html" in out


def test_redact_headers_mapping() -> None:
    headers = redact_headers(
        {"Authorization": f"Bearer {SYNTHETIC_TOKEN}", "X-Api-Key": SYNTHETIC_TOKEN, "Accept": "application/json"}
    )

    assert headers["Authorization"] == REDACTED
    assert headers["X-Api-Key"] == REDACTED
    assert headers["Accept"] == "application/json"


def test_redacts_configured_secret_values_anywhere(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", SYNTHETIC_TOKEN)
    http_module.get_settings.cache_clear()

    assert SYNTHETIC_TOKEN not in redact(f"upstream said: invalid credential {SYNTHETIC_TOKEN}")


def test_redact_accepts_non_strings() -> None:
    assert SYNTHETIC_TOKEN not in redact(RuntimeError(f"boom ?token={SYNTHETIC_TOKEN}"))


@pytest.mark.asyncio
async def test_http_error_message_does_not_leak_token() -> None:
    client = make_client(lambda request: httpx.Response(404))

    with pytest.raises(HttpRequestError) as caught:
        await client.get_text(f"https://mcp.example.invalid/mcp?token={SYNTHETIC_TOKEN}")

    assert SYNTHETIC_TOKEN not in str(caught.value)
    assert caught.value.status_code == 404
    assert SYNTHETIC_TOKEN not in repr(caught.value.__cause__)


@pytest.mark.asyncio
async def test_transport_error_message_does_not_leak_token() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connect failed", request=request)

    client = make_client(boom)

    with pytest.raises(HttpRequestError) as caught:
        await client.request("GET", f"https://mcp.example.invalid/mcp?token={SYNTHETIC_TOKEN}", retries=0)

    assert SYNTHETIC_TOKEN not in str(caught.value)


@pytest.mark.asyncio
async def test_mcp_tool_errors_are_redacted(monkeypatch: pytest.MonkeyPatch) -> None:
    async def failing(_arguments: dict[str, object]) -> dict[str, object]:
        raise RuntimeError(f"Remote MCP failed for https://mcp.example.invalid/mcp?token={SYNTHETIC_TOKEN}")

    monkeypatch.setattr(mcp_server, "_brightdata_search", failing)

    with pytest.raises(RuntimeError) as caught:
        await mcp_server.call_tool("brightdata_search", {"query": "x"})

    assert SYNTHETIC_TOKEN not in str(caught.value)
    assert REDACTED in str(caught.value)


def test_mcp_json_output_is_redacted() -> None:
    result = mcp_server._json_result({"url": f"https://x.invalid/?token={SYNTHETIC_TOKEN}"})

    assert SYNTHETIC_TOKEN not in result[0].text
    assert json.loads(result[0].text)["url"].endswith(REDACTED)
