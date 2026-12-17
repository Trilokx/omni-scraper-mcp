"""Level 2 workflow: authorized Playwright retrieval and JSON interception."""

from __future__ import annotations

import json
from urllib.parse import urlparse

from omni_scraper.connectors.http import get_settings
from omni_scraper.pipelines.normalize import (
    ConnectorError,
    NormalizedDocument,
    ScrapeResult,
    normalize_document,
)
from omni_scraper.skills.browser_session import BrowserSession
from omni_scraper.skills.network_intercept import NetworkCapture
from omni_scraper.skills.self_healing_parser import SelfHealingParser


class StandardPath:
    """Render an authorized page, preferring clean JSON over HTML parsing."""

    def __init__(self, *, storage_state: str | None = None) -> None:
        self.storage_state = storage_state

    async def run(self, query: str, *, limit: int = 25) -> ScrapeResult:
        url = query.removeprefix("standard:").strip()
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            return ScrapeResult(
                query=query,
                errors=[ConnectorError(source="standard", message="Standard path requires an http(s) URL")],
                metadata={"workflow": "standard"},
            )
        capture = NetworkCapture(max_entries=limit)
        documents: list[NormalizedDocument] = []
        try:
            session = BrowserSession(headless=True, storage_state=self.storage_state)
            async with session.page() as page:
                capture.attach(page)
                await page.goto(url, wait_until="domcontentloaded", timeout=int(get_settings().http_timeout * 1000))  # type: ignore[attr-defined]
                await page.wait_for_timeout(1500)  # type: ignore[attr-defined]
                html = await page.content()  # type: ignore[attr-defined]
                for item in capture.captured[:limit]:
                    documents.append(
                        normalize_document(
                            source="standard",
                            title=urlparse(item.url).path or item.url,
                            content=json.dumps(item.data, ensure_ascii=False)[:12000],
                            url=item.url,
                            raw_metadata={"status": item.status, "content_type": item.content_type},
                        )
                    )
                if not documents:
                    parsed_page = SelfHealingParser().parse(html, url=url)
                    documents.append(
                        normalize_document(
                            source="standard",
                            title=parsed_page.title or parsed.path or url,
                            content=parsed_page.text,
                            url=url,
                            raw_metadata={"strategy": parsed_page.strategy, "json_ld": parsed_page.metadata.get("json_ld", [])},
                        )
                    )
            return ScrapeResult(query=query, documents=documents[:limit], metadata={"workflow": "standard"})
        except Exception as exc:  # noqa: BLE001 - browser boundary isolates failures
            return ScrapeResult(
                query=query,
                errors=[ConnectorError(source="standard", message=str(exc), retryable=True)],
                metadata={"workflow": "standard"},
            )


def _page_title(html: str, fallback: str) -> str:
    parsed = SelfHealingParser().parse(html)
    return parsed.title or fallback