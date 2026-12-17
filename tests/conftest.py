"""Shared fixtures: no test in this suite touches the network or a real browser."""

from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest

from omni_scraper.connectors import http as http_module
from omni_scraper.connectors.http import HttpClient

SYNTHETIC_TOKEN = "tok_synthetic_0123456789abcdef"


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Keep real credentials, .env files and data directories out of every test."""

    for name in (
        "GITHUB_TOKEN",
        "SCRAPECREATORS_API_KEY",
        "APIFY_API_TOKEN",
        "BRIGHTDATA_API_TOKEN",
        "BRIGHTDATA_MCP_URL",
        "BRIGHTDATA_USERNAME",
        "BRIGHTDATA_PASSWORD",
        "OPENROUTER_API_KEY",
        "JEV_API_URL",
        "JEV_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    sandbox = tmp_path_factory.mktemp("omni-home")
    monkeypatch.setenv("OMNI_CONFIG_DIR", str(sandbox / "config"))
    monkeypatch.setenv("OMNI_DATA_DIR", str(sandbox / "data"))
    monkeypatch.chdir(sandbox)
    http_module.get_settings.cache_clear()
    yield
    http_module.get_settings.cache_clear()


def make_client(handler: httpx.MockTransport | object) -> HttpClient:
    """Build an HttpClient whose transport is a mock (no network)."""

    transport = handler if isinstance(handler, httpx.MockTransport) else httpx.MockTransport(handler)  # type: ignore[arg-type]
    return HttpClient(client=httpx.AsyncClient(transport=transport))
