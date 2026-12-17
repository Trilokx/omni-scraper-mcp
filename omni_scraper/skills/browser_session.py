"""Playwright session helper.

Provides a standard browser context with explicit headers and optional
storage-state persistence for pages the operator is authorized to access.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from omni_scraper.connectors.http import RuntimeSettings, get_settings

BROWSER_EXTRA_HINT = (
    "The browser route needs the optional 'browser' extra. Install it with "
    "`pip install \"omni-scraper-mcp[browser]\"` (or `uv sync --extra browser` in a checkout) "
    "and then run `playwright install chromium`."
)


class BrowserUnavailableError(RuntimeError):
    """Raised when the browser route is used without the optional Playwright dependency."""


class BrowserSession:
    """Manage one Playwright browser context with explicit, auditable settings."""

    def __init__(
        self,
        *,
        headless: bool = True,
        storage_state: str | Path | None = None,
        settings: RuntimeSettings | None = None,
    ) -> None:
        self.headless = headless
        self.storage_state = Path(storage_state) if storage_state else None
        self.settings = settings or get_settings()

    @asynccontextmanager
    async def page(self) -> AsyncIterator[object]:
        """Yield a Playwright page and always close browser resources."""

        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise BrowserUnavailableError(BROWSER_EXTRA_HINT) from exc

        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=self.headless)
            storage_state = (
                str(self.storage_state)
                if self.storage_state and self.storage_state.exists()
                else None
            )
            context = await browser.new_context(
                user_agent=self.settings.user_agent,
                locale="en-US",
                storage_state=storage_state,
            )
            try:
                page = await context.new_page()
                yield page
            finally:
                await context.close()
                await browser.close()


def browser_headers() -> dict[str, str]:
    """Return ordinary browser request headers for authorized sessions."""

    settings = get_settings()
    return {
        "User-Agent": settings.user_agent,
        "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }