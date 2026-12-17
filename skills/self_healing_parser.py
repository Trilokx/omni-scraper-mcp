"""Resilient HTML parser with deterministic selector fallbacks."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from bs4 import BeautifulSoup


@dataclass(slots=True)
class ParsedPage:
    """Extracted page fields plus the selector strategy that succeeded."""

    title: str
    text: str
    links: list[str]
    strategy: str
    metadata: dict[str, Any]


class SelfHealingParser:
    """Try structured data first, then progressively broader DOM selectors."""

    def __init__(
        self,
        *,
        title_selectors: Iterable[str] = ("h1", "title", "[data-testid='title']"),
        content_selectors: Iterable[str] = ("main", "article", "[role='main']", "body"),
    ) -> None:
        self.title_selectors = tuple(title_selectors)
        self.content_selectors = tuple(content_selectors)

    def parse(self, html: str, *, url: str = "") -> ParsedPage:
        """Parse HTML without executing untrusted scripts."""

        soup = BeautifulSoup(html, "lxml")
        structured = self._extract_json_ld(soup)
        title = ""
        strategy = "none"
        for selector in self.title_selectors:
            node = soup.select_one(selector)
            if node and node.get_text(" ", strip=True):
                title = node.get_text(" ", strip=True)
                strategy = f"title:{selector}"
                break
        content = ""
        for selector in self.content_selectors:
            node = soup.select_one(selector)
            if node:
                text = node.get_text("\n", strip=True)
                if text:
                    content = text
                    strategy = f"{strategy}+content:{selector}" if strategy != "none" else f"content:{selector}"
                    break
        links = [str(anchor.get("href")) for anchor in soup.select("a[href]")[:100]]
        return ParsedPage(
            title=title,
            text=content,
            links=links,
            strategy=strategy,
            metadata={"url": url, "json_ld": structured},
        )

    def _extract_json_ld(self, soup: BeautifulSoup) -> list[Mapping[str, Any]]:
        records: list[Mapping[str, Any]] = []
        for node in soup.select("script[type='application/ld+json']"):
            raw = node.string or node.get_text()
            try:
                parsed = json.loads(raw)
            except (TypeError, json.JSONDecodeError):
                continue
            if isinstance(parsed, dict):
                records.append(parsed)
            elif isinstance(parsed, list):
                records.extend(item for item in parsed if isinstance(item, dict))
        return records