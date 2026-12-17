"""Small offline unit tests: throttling, backoff, HTTP retry, network capture, feed sources."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from omni_scraper.connectors.base import UnsupportedQuery
from omni_scraper.connectors.http import HttpRequestError
from omni_scraper.connectors.public_sources.stocktwits import StocktwitsConnector
from omni_scraper.connectors.public_sources.techmeme import TechmemeConnector
from omni_scraper.skills.network_intercept import NetworkCapture
from omni_scraper.skills.rate_limiter import AdaptiveRateLimiter, BackoffPolicy
from tests.conftest import make_client

FEED = """<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>Agents get a protocol</title><link>https://example.invalid/a</link><guid>a</guid>
<description>MCP news</description><pubDate>Mon, 01 Jan 2024 10:00:00 GMT</pubDate></item>
<item><title>Unrelated</title><link>https://example.invalid/b</link><guid>b</guid>
<description>other</description><pubDate>Mon, 01 Jan 2024 11:00:00 GMT</pubDate></item>
</channel></rss>"""


@pytest.mark.asyncio
async def test_techmeme_filters_by_query() -> None:
    documents = await TechmemeConnector(client=make_client(lambda r: httpx.Response(200, text=FEED))).fetch("protocol", limit=5)

    assert [d.title for d in documents] == ["Agents get a protocol"]


@pytest.mark.asyncio
async def test_stocktwits_validates_symbol_and_maps_messages() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"messages": [{"id": 1, "body": "text", "created_at": "2024-01-01T00:00:00Z", "entities": {"sentiment": {"basic": "Bullish"}}, "likes": {"total": 2}}]},
        )

    connector = StocktwitsConnector(client=make_client(handler))

    with pytest.raises(UnsupportedQuery):
        await connector.fetch("not a ticker")
    documents = await connector.fetch("aapl")

    assert documents[0].metrics.sentiment_score == 1.0
    assert documents[0].metrics.engagement == 2


@pytest.mark.asyncio
async def test_http_client_retries_transient_status_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(503) if calls["n"] < 3 else httpx.Response(200, json={"ok": True})

    payload = await make_client(handler).get_json("https://example.invalid/x")

    assert payload == {"ok": True}
    assert calls["n"] == 3
    assert len(sleeps) == 2


@pytest.mark.asyncio
async def test_http_client_gives_up_after_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)

    with pytest.raises(HttpRequestError) as caught:
        await make_client(lambda r: httpx.Response(500)).request("GET", "https://example.invalid/x", retries=1)

    assert caught.value.status_code == 500
    assert caught.value.retryable is True


@pytest.mark.asyncio
async def test_rate_limiter_and_backoff() -> None:
    limiter = AdaptiveRateLimiter(requests_per_second=1000.0, burst=2)
    for _ in range(4):
        await limiter.acquire()
    await limiter.penalize(0.0)
    await limiter.acquire()

    policy = BackoffPolicy(base_seconds=1.0, max_seconds=4.0, jitter_ratio=0.0)
    assert [policy.delay(n) for n in range(4)] == [1.0, 2.0, 4.0, 4.0]


class FakeResponse:
    def __init__(self, url: str, content_type: str, body: bytes, status: int = 200) -> None:
        self.url, self.headers, self.status = url, {"content-type": content_type}, status
        self._body = body

    async def body(self) -> bytes:
        return self._body


@pytest.mark.asyncio
async def test_network_capture_keeps_only_json_api_responses() -> None:
    capture = NetworkCapture(max_entries=2)
    good = FakeResponse("https://example.invalid/api/items", "application/json", json.dumps({"a": 1}).encode())
    html = FakeResponse("https://example.invalid/api/page", "text/html", b"<html>")
    other = FakeResponse("https://example.invalid/static/app.js", "application/json", b"{}")
    broken = FakeResponse("https://example.invalid/api/broken", "application/json", b"not json")

    class Page:
        handler: Any = None

        def on(self, _event: str, handler: Any) -> None:
            self.handler = handler

    page = Page()
    capture.attach(page)
    for response in (good, html, other, broken, good, good):
        await page.handler(response)

    assert len(capture.captured) == 2
    assert capture.as_json()[0]["data"] == {"a": 1}
