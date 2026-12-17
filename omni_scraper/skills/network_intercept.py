"""Capture clean JSON responses from browser XHR/Fetch/GraphQL traffic."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # playwright is an optional extra (omni-scraper-mcp[browser])
    from playwright.async_api import Response


@dataclass(slots=True)
class CapturedResponse:
    """A browser response captured for downstream parsing."""

    url: str
    status: int
    content_type: str
    data: Any


@dataclass(slots=True)
class NetworkCapture:
    """Attach to a Playwright page and collect qualifying responses."""

    url_fragments: tuple[str, ...] = ("/api", "/graphql", "xhr", "fetch")
    max_entries: int = 50
    max_body_bytes: int = 2_000_000
    captured: list[CapturedResponse] = field(default_factory=list)

    def attach(self, page: object) -> None:
        """Register a response listener on a Playwright page."""

        page.on("response", self._handle_response)  # type: ignore[attr-defined]

    async def _handle_response(self, response: Response) -> None:
        if len(self.captured) >= self.max_entries:
            return
        url = response.url
        if self.url_fragments and not any(fragment in url for fragment in self.url_fragments):
            return
        content_type = (response.headers or {}).get("content-type", "")
        if "json" not in content_type.lower() and "graphql" not in url.lower():
            return
        try:
            body = await response.body()
            if len(body) > self.max_body_bytes:
                return
            payload = json.loads(body)
        except Exception:  # noqa: BLE001 - malformed or inaccessible responses are skipped
            return
        self.captured.append(
            CapturedResponse(
                url=url,
                status=response.status,
                content_type=content_type,
                data=payload,
            )
        )

    def as_json(self) -> list[dict[str, Any]]:
        """Return captured responses in a serializable form."""

        return [
            {
                "url": item.url,
                "status": item.status,
                "content_type": item.content_type,
                "data": item.data,
            }
            for item in self.captured
        ]