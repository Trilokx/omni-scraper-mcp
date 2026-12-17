"""HTTP client, retry policy and environment-backed runtime settings."""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any, Self

import httpx
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

LOGGER = logging.getLogger(__name__)


class RuntimeSettings(BaseSettings):
    """Runtime configuration loaded from environment variables or ``.env``."""

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[1] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    http_timeout: float = Field(30.0, alias="OMNI_HTTP_TIMEOUT")
    max_concurrency: int = Field(6, alias="OMNI_MAX_CONCURRENCY")
    user_agent: str = Field(
        "OmniScraper/1.0 (+https://example.invalid/contact)",
        alias="OMNI_USER_AGENT",
    )
    log_level: str = Field("INFO", alias="OMNI_LOG_LEVEL")
    github_token: str | None = Field(None, alias="GITHUB_TOKEN")
    scrapecreators_api_key: str | None = Field(None, alias="SCRAPECREATORS_API_KEY")
    scrapecreators_base_url: str = Field(
        "https://api.scrapecreators.com",
        alias="SCRAPECREATORS_BASE_URL",
    )
    scrapecreators_default_platforms: str = Field(
        "tiktok",
        alias="SCRAPECREATORS_DEFAULT_PLATFORMS",
    )
    scrapecreators_mcp_url: str = Field(
        "https://api.scrapecreators.com/mcp",
        alias="SCRAPECREATORS_MCP_URL",
    )
    apify_api_token: str | None = Field(None, alias="APIFY_API_TOKEN")
    apify_actor: str = Field(
        "compass/crawler-google-places",
        alias="APIFY_ACTOR",
    )
    apify_mcp_url: str = Field(
        "https://mcp.apify.com",
        alias="APIFY_MCP_URL",
    )
    brightdata_api_token: str | None = Field(None, alias="BRIGHTDATA_API_TOKEN")
    brightdata_mcp_url: str | None = Field(None, alias="BRIGHTDATA_MCP_URL")
    brightdata_username: str | None = Field(None, alias="BRIGHTDATA_USERNAME")
    brightdata_password: str | None = Field(None, alias="BRIGHTDATA_PASSWORD")
    brightdata_zone: str = Field("web_unlocker", alias="BRIGHTDATA_ZONE")
    openrouter_api_key: str | None = Field(None, alias="OPENROUTER_API_KEY")
    openrouter_base_url: str = Field(
        "https://openrouter.ai/api",
        alias="OPENROUTER_BASE_URL",
    )
    openrouter_jev_model: str = Field(
        "typesafe/jev-1.13",
        alias="OPENROUTER_JEV_MODEL",
    )
    last30days_python: str | None = Field(None, alias="LAST30DAYS_PYTHON")
    last30days_engine: str | None = Field(None, alias="LAST30DAYS_ENGINE")
    last30days_default_search: str | None = Field(None, alias="LAST30DAYS_DEFAULT_SEARCH")
    last30days_config_dir: str | None = Field(None, alias="LAST30DAYS_CONFIG_DIR")
    last30days_memory_dir: str | None = Field(None, alias="LAST30DAYS_MEMORY_DIR")
    jev_api_url: str | None = Field(None, alias="JEV_API_URL")
    jev_api_key: str | None = Field(None, alias="JEV_API_KEY")


@lru_cache(maxsize=1)
def get_settings() -> RuntimeSettings:
    """Return process-wide settings."""

    return RuntimeSettings()


class HttpRequestError(RuntimeError):
    """HTTP failure after retries, preserving status information for routing."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code

    @property
    def retryable(self) -> bool:
        return self.status_code is None or self.status_code in {408, 429, 500, 502, 503, 504}


class HttpClient:
    """Small async HTTP wrapper with bounded concurrency and retry support."""

    def __init__(
        self,
        *,
        settings: RuntimeSettings | None = None,
        headers: Mapping[str, str] | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._owns_client = client is None
        self._semaphore = asyncio.Semaphore(max(1, self.settings.max_concurrency))
        base_headers = {
            "User-Agent": self.settings.user_agent,
            "Accept": "application/json, text/plain, */*",
        }
        base_headers.update(headers or {})
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(self.settings.http_timeout),
            follow_redirects=True,
            headers=base_headers,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def request(
        self,
        method: str,
        url: str,
        *,
        retries: int = 3,
        backoff: float = 0.6,
        **kwargs: Any,
    ) -> httpx.Response:
        """Execute a request with exponential backoff for transient failures."""

        last_error: Exception | None = None
        for attempt in range(retries + 1):
            try:
                async with self._semaphore:
                    response = await self._client.request(method, url, **kwargs)
                if response.status_code < 400:
                    return response
                if response.status_code not in {408, 425, 429, 500, 502, 503, 504}:
                    response.raise_for_status()
                retry_after = response.headers.get("retry-after")
                delay = float(retry_after) if retry_after and retry_after.isdigit() else 0
                if attempt < retries:
                    sleep_for = max(delay, backoff * (2**attempt)) + random.uniform(0, 0.25)
                    LOGGER.warning(
                        "HTTP %s for %s; retrying in %.2fs",
                        response.status_code,
                        url,
                        sleep_for,
                    )
                    await asyncio.sleep(sleep_for)
                    continue
                raise HttpRequestError(
                    f"HTTP {response.status_code} for {url}",
                    status_code=response.status_code,
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                if attempt >= retries:
                    break
                sleep_for = backoff * (2**attempt) + random.uniform(0, 0.25)
                await asyncio.sleep(sleep_for)
        raise HttpRequestError(f"Request failed for {url}: {last_error}")

    async def get_json(
        self,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        **kwargs: Any,
    ) -> Any:
        response = await self.request("GET", url, params=params, headers=headers, **kwargs)
        return response.json()

    async def get_text(
        self,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        **kwargs: Any,
    ) -> str:
        response = await self.request("GET", url, params=params, headers=headers, **kwargs)
        return response.text


def configure_logging(level: str | None = None) -> None:
    """Configure concise process logging once."""

    resolved = (level or get_settings().log_level).upper()
    logging.basicConfig(
        level=getattr(logging, resolved, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
