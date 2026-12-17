"""Direct Polymarket connector with monitoring-grade market fields.

The vendored ``public_sources.polymarket`` connector answers text search
questions. This connector talks to the same public Gamma API but keeps the
numeric market state (odds, 1h/24h change, liquidity, volume, spread, token ids)
so monitoring flows and evaluators can reason about real price movement.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable, Mapping
from typing import Any

import httpx

from omni_scraper.connectors.base import BaseConnector
from omni_scraper.connectors.http import HttpClient, HttpRequestError
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document

PAGE_SIZE = 100
MAX_PAGES = 25
MIN_PAGES = 3

THEME_PATTERNS: Mapping[str, str] = {
    "crypto": r"\b(bitcoin|btc|eth|ethereum|solana|sol|xrp|doge|crypto|stablecoin|defi|binance|coinbase|etf)\b",
    "fed": r"\b(fed|fomc|rate cut|interest rate|cpi|inflation|recession|powell|treasury|yield)\b",
    "ai": r"\b(ai|openai|anthropic|nvidia|gpt|gemini|llm|robot|tesla|spacex)\b",
    "macro": r"\b(tariff|gdp|unemployment|jobs|s&p|nasdaq|trade deal|debt ceiling)\b",
    "energy": r"\b(oil|crude|opec|brent|wti|natural gas)\b",
    "geopolitics": r"\b(iran|hormuz|ceasefire|russia|ukraine|taiwan|israel)\b",
}

_DIRECTIVE_RE = re.compile(r"(?:^|\s)(theme|min_liquidity|min_volume):(\S+)")


def parse_query(query: str) -> tuple[str | None, float, float, str]:
    """Split ``theme:crypto min_liquidity:20000 movers`` into filters and text."""

    theme: str | None = None
    min_liquidity = 0.0
    min_volume = 0.0
    for key, raw in _DIRECTIVE_RE.findall(query or ""):
        if key == "theme":
            candidate = raw.strip().casefold()
            theme = candidate if candidate in THEME_PATTERNS or candidate == "all" else None
        elif key == "min_liquidity":
            min_liquidity = _to_float(raw)
        elif key == "min_volume":
            min_volume = _to_float(raw)
    text = _DIRECTIVE_RE.sub(" ", query or "").replace("movers", " ").strip()
    return theme, min_liquidity, min_volume, text


def market_metrics(market: Mapping[str, Any]) -> dict[str, Any]:
    """Extract the numeric market state that monitoring needs."""

    prices = _json_list(market.get("outcomePrices"))
    outcomes = _json_list(market.get("outcomes"))
    yes_index = next((i for i, value in enumerate(outcomes) if str(value).casefold() == "yes"), None)
    yes_price = _to_float(prices[yes_index]) if yes_index is not None and yes_index < len(prices) else None
    change_24h = _to_float(market.get("oneDayPriceChange")) * 100
    change_1h = _to_float(market.get("oneHourPriceChange")) * 100
    liquidity = _to_float(market.get("liquidityNum") or market.get("liquidity"))
    volume_24h = _to_float(market.get("volume24hr") or market.get("volumeNum"))
    question = str(market.get("question") or market.get("title") or "")
    slug = str(market.get("slug") or "")
    theme = _match_theme(question, slug)
    move_score = abs(change_24h) * math.log10(max(liquidity, 10.0))
    return {
        "theme": theme,
        "outcomes": outcomes,
        "outcome_prices": prices,
        "yes_price": round(yes_price, 4) if yes_price is not None else None,
        "change_1h": round(change_1h, 2),
        "change_24h": round(change_24h, 2),
        "liquidity": round(liquidity, 2),
        "volume_24h": round(volume_24h, 2),
        "spread": _to_float(market.get("spread")),
        "best_bid": _to_float(market.get("bestBid")),
        "best_ask": _to_float(market.get("bestAsk")),
        "end_date": market.get("endDate"),
        "active": bool(market.get("active", True)),
        "slug": slug,
        "move_score": round(move_score, 4),
    }


def select_markets(
    markets: Iterable[Mapping[str, Any]],
    *,
    theme: str | None = None,
    min_liquidity: float = 0.0,
    min_volume: float = 0.0,
    text: str = "",
    limit: int = 25,
) -> list[Mapping[str, Any]]:
    """Filter and rank markets by movement relevance."""

    needle = (text or "").casefold()
    selected: list[tuple[float, Mapping[str, Any], dict[str, Any]]] = []
    for market in markets:
        if not isinstance(market, Mapping):
            continue
        if market.get("closed"):
            continue
        metrics = market_metrics(market)
        if theme and theme != "all" and metrics["theme"] != theme:
            continue
        if metrics["liquidity"] < float(min_liquidity or 0):
            continue
        if metrics["volume_24h"] < float(min_volume or 0):
            continue
        if needle:
            haystack = (str(market.get("question") or "") + " " + str(market.get("slug") or "")).casefold()
            if needle not in haystack:
                continue
        selected.append((float(metrics["move_score"]), market, metrics))
    selected.sort(key=lambda item: -item[0])
    return [market for _, market, _ in selected[: max(int(limit), 1)]]


class PolymarketMarketsConnector(BaseConnector):
    """Fetch active Polymarket markets with numeric movement fields."""

    name = "polymarket_markets"
    endpoint = "https://gamma-api.polymarket.com/markets"

    def __init__(self, client: HttpClient | None = None) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        theme, min_liquidity, min_volume, text = parse_query(query)
        markets = await self._fetch_pages(
            limit,
            theme=theme,
            min_liquidity=min_liquidity,
            min_volume=min_volume,
            text=text,
        )
        return [
            to_document(market)
            for market in select_markets(
                markets,
                theme=theme,
                min_liquidity=min_liquidity,
                min_volume=min_volume,
                text=text,
                limit=limit,
            )
        ]

    async def _fetch_pages(
        self,
        limit: int,
        *,
        theme: str | None = None,
        min_liquidity: float = 0.0,
        min_volume: float = 0.0,
        text: str = "",
    ) -> list[dict[str, Any]]:
        """Walk pages until enough markets match, then stop early."""

        wanted = max(int(limit), 1)
        collected: list[dict[str, Any]] = []
        for page in range(MAX_PAGES):
            try:
                payload = await self._client.get_json(
                    self.endpoint,
                    params={"closed": "false", "active": "true", "order": "volume24hr", "ascending": "false", "limit": PAGE_SIZE, "offset": page * PAGE_SIZE},
                )
            except (HttpRequestError, httpx.HTTPStatusError) as exc:
                status = exc.status_code if isinstance(exc, HttpRequestError) else exc.response.status_code
                if page > 0 and status == 422:
                    break
                raise
            batch = payload if isinstance(payload, list) else payload.get("data", [])
            if not batch:
                break
            collected.extend(item for item in batch if isinstance(item, dict))
            if len(batch) < PAGE_SIZE:
                break
            if page + 1 >= MIN_PAGES:
                matches = select_markets(
                    collected,
                    theme=theme,
                    min_liquidity=min_liquidity,
                    min_volume=min_volume,
                    text=text,
                    limit=wanted,
                )
                if len(matches) >= wanted:
                    break
        return collected

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()


def to_document(market: Mapping[str, Any]) -> NormalizedDocument:
    """Convert one raw market into a normalized document."""

    metrics = market_metrics(market)
    slug = metrics["slug"] or str(market.get("id") or "")
    odds = ", ".join(
        f"{name}: {price}"
        for name, price in zip(metrics["outcomes"], metrics["outcome_prices"], strict=False)
    )
    content = "\n\n".join(
        part
        for part in (
            str(market.get("description") or "").strip(),
            f"Odds: {odds}" if odds else "",
            "YES {yes} ({change:+.1f} pp in 24h, {hour:+.1f} pp in 1h), "
            "liquidity ${liq:,.0f}, 24h volume ${vol:,.0f}, spread {spread:.3f}".format(
                yes=f"{metrics['yes_price']:.2f}" if metrics["yes_price"] is not None else "unknown",
                change=metrics["change_24h"],
                hour=metrics["change_1h"],
                liq=metrics["liquidity"],
                vol=metrics["volume_24h"],
                spread=metrics["spread"],
            ),
        )
        if part
    )
    return normalize_document(
        source="polymarket_markets",
        record_id=str(market.get("id") or slug or "") or None,
        title=market.get("question") or market.get("title"),
        content=content,
        url=f"https://polymarket.com/event/{slug}" if slug else "",
        timestamp=market.get("updatedAt") or market.get("endDate") or market.get("createdAt"),
        engagement=metrics["volume_24h"],
        raw_metadata=metrics,
    )


def _match_theme(question: str, slug: str) -> str:
    haystack = f"{question} {slug}"
    for theme, pattern in THEME_PATTERNS.items():
        if re.search(pattern, haystack, re.IGNORECASE):
            return theme
    return "other"


def _json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return [part.strip() for part in value.split(",") if part.strip()]
        return parsed if isinstance(parsed, list) else []
    return []


def _to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
