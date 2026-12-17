"""ScrapeCreators connector for supported public social-media search routes."""

from __future__ import annotations

from typing import Any

from omni_scraper.connectors.base import BaseConnector, UnsupportedQuery
from omni_scraper.connectors.http import HttpClient, HttpRequestError, get_settings
from omni_scraper.pipelines.normalize import (
    NormalizedDocument,
    deduplicate_documents,
    normalize_document,
)

SUPPORTED_PLATFORMS = ("tiktok", "instagram", "threads", "reddit", "pinterest")
PLATFORM_ALIASES = {
    "tiktok": "tiktok",
    "instagram": "instagram",
    "ig": "instagram",
    "threads": "threads",
    "reddit": "reddit",
    "pinterest": "pinterest",
}


class ScrapeCreatorsConnector(BaseConnector):
    """Search TikTok, Instagram, Threads, Reddit and Pinterest.

    Query syntax:
    - ``tiktok:AI agents`` searches one platform.
    - ``platforms:tiktok,reddit|AI agents`` searches selected platforms.
    - ``all:AI agents`` searches every supported platform.
    - A plain query uses ``SCRAPECREATORS_DEFAULT_PLATFORMS``.
    """

    name = "scrape_creators"

    def __init__(self, client: HttpClient | None = None) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None

    @property
    def _headers(self) -> dict[str, str]:
        token = get_settings().scrapecreators_api_key
        if not token:
            raise UnsupportedQuery("SCRAPECREATORS_API_KEY is not configured")
        return {"x-api-key": token, "Accept": "application/json"}

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        platforms, effective_query = self._parse_query(query)
        documents: list[NormalizedDocument] = []
        errors: list[str] = []
        for platform in platforms:
            try:
                documents.extend(await self._search_platform(platform, effective_query, limit))
            except Exception as exc:  # noqa: BLE001 - one platform must not block the batch
                errors.append(f"{platform}: {exc}")
        if not documents and errors:
            raise HttpRequestError("; ".join(errors))
        return deduplicate_documents(documents)[: limit * len(platforms)]

    async def credit_balance(self) -> float | None:
        """Return the current ScrapeCreators credit balance without consuming credits."""

        payload = await self._client.get_json(
            f"{get_settings().scrapecreators_base_url.rstrip('/')}/v1/account/credit-balance",
            headers=self._headers,
        )
        if isinstance(payload, dict):
            value = payload.get("creditCount") or payload.get("credits_remaining") or payload.get("balance")
            if value is None:
                return None
            try:
                return float(value)
            except (TypeError, ValueError):
                return None
        return None

    def _parse_query(self, query: str) -> tuple[tuple[str, ...], str]:
        raw = query.strip()
        if raw.startswith("all:"):
            return SUPPORTED_PLATFORMS, raw[len("all:") :].strip()
        if raw.startswith("platforms:"):
            selector, separator, effective = raw[len("platforms:") :].partition("|")
            if not separator or not effective.strip():
                raise UnsupportedQuery("Use platforms:tiktok,reddit|<query>")
            return _normalize_platforms(selector.split(",")), effective.strip()
        prefix, separator, effective = raw.partition(":")
        if separator and prefix.casefold() in PLATFORM_ALIASES:
            if not effective.strip():
                raise UnsupportedQuery(f"Missing query after {prefix}:")
            return (PLATFORM_ALIASES[prefix.casefold()],), effective.strip()
        defaults = get_settings().scrapecreators_default_platforms.split(",")
        return _normalize_platforms(defaults), raw

    async def _search_platform(
        self,
        platform: str,
        query: str,
        limit: int,
    ) -> list[NormalizedDocument]:
        base = get_settings().scrapecreators_base_url.rstrip("/")
        if platform == "tiktok":
            payload = await self._client.get_json(
                f"{base}/v1/tiktok/search/keyword",
                params={"query": query, "sort_by": "relevance"},
                headers=self._headers,
            )
            items = _unwrap(payload.get("search_item_list") or payload.get("data") or [])
            return [_normalize_tiktok(item, query) for item in items[:limit]]

        if platform == "instagram":
            try:
                payload = await self._client.get_json(
                    f"{base}/v2/instagram/reels/search",
                    params={"query": query},
                    headers=self._headers,
                )
            except HttpRequestError as exc:
                if exc.status_code != 500 or " " not in query:
                    raise
                payload = await self._client.get_json(
                    f"{base}/v2/instagram/reels/search",
                    params={"query": "".join(query.split()).lower()},
                    headers=self._headers,
                )
            items = payload.get("reels") or payload.get("items") or payload.get("data") or []
            return [_normalize_instagram(item, query) for item in items[:limit]]

        if platform == "threads":
            payload = await self._client.get_json(
                f"{base}/v1/threads/search",
                params={"query": query, "trim": "true"},
                headers=self._headers,
            )
            items = payload.get("posts") or payload.get("items") or payload.get("data") or []
            return [_normalize_threads(item, query) for item in items[:limit]]

        if platform == "reddit":
            payload = await self._client.get_json(
                f"{base}/v1/reddit/search",
                params={"query": query, "filter": "posts", "sort": "relevance", "timeframe": "month", "trim": "true"},
                headers=self._headers,
            )
            items = payload.get("posts") or payload.get("items") or payload.get("data") or []
            return [_normalize_reddit(item, query) for item in items[:limit]]

        if platform == "pinterest":
            payload = await self._client.get_json(
                f"{base}/v1/pinterest/search",
                params={"query": query, "trim": "true"},
                headers=self._headers,
            )
            items = payload.get("pins") or payload.get("results") or payload.get("items") or payload.get("data") or []
            return [_normalize_pinterest(item, query) for item in items[:limit]]

        raise UnsupportedQuery(f"Unsupported ScrapeCreators platform: {platform}")

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()


def _normalize_platforms(values: list[str]) -> tuple[str, ...]:
    normalized: list[str] = []
    for value in values:
        platform = PLATFORM_ALIASES.get(value.strip().casefold())
        if platform and platform not in normalized:
            normalized.append(platform)
    if not normalized:
        raise UnsupportedQuery(
            f"No supported platforms selected. Supported: {', '.join(SUPPORTED_PLATFORMS)}"
        )
    return tuple(normalized)


def _unwrap(items: list[Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        nested = item.get("aweme_info")
        result.append(nested if isinstance(nested, dict) else item)
    return result


def _normalize_tiktok(item: dict[str, Any], query: str) -> NormalizedDocument:
    stats_raw = item.get("statistics")
    stats: dict[str, Any] = stats_raw if isinstance(stats_raw, dict) else {}
    author_raw = item.get("author")
    author: dict[str, Any] = author_raw if isinstance(author_raw, dict) else {}
    text = str(item.get("desc") or "")
    video_id = str(item.get("aweme_id") or "")
    handle = str(author.get("unique_id") or "")
    url = str(item.get("share_url") or "").split("?")[0]
    if not url and handle and video_id:
        url = f"https://www.tiktok.com/@{handle}/video/{video_id}"
    return normalize_document(
        source="scrape_creators:tiktok",
        record_id=video_id or None,
        title=f"TikTok @{handle}" if handle else f"TikTok: {query}",
        content=text,
        url=url,
        timestamp=item.get("create_time"),
        engagement=_sum_numbers(stats.get("play_count"), stats.get("digg_count"), stats.get("comment_count"), stats.get("share_count")),
        raw_metadata={"platform": "tiktok", "query": query, "author": handle, "statistics": stats},
    )


def _normalize_instagram(item: dict[str, Any], query: str) -> NormalizedDocument:
    caption = item.get("caption")
    text = caption.get("text", "") if isinstance(caption, dict) else str(caption or item.get("text") or "")
    owner = item.get("owner") or item.get("user") or {}
    handle = owner.get("username", "") if isinstance(owner, dict) else ""
    shortcode = item.get("shortcode") or item.get("code") or ""
    url = item.get("url") or (f"https://www.instagram.com/reel/{shortcode}" if shortcode else "")
    engagement = _sum_numbers(
        item.get("video_play_count"),
        item.get("video_view_count"),
        item.get("play_count"),
        item.get("like_count"),
        item.get("comment_count"),
    )
    return normalize_document(
        source="scrape_creators:instagram",
        record_id=str(item.get("id") or item.get("pk") or shortcode or "") or None,
        title=f"Instagram @{handle}" if handle else f"Instagram: {query}",
        content=text,
        url=url,
        timestamp=item.get("taken_at") or item.get("created_at"),
        engagement=engagement,
        raw_metadata={"platform": "instagram", "query": query, "author": handle},
    )


def _normalize_threads(item: dict[str, Any], query: str) -> NormalizedDocument:
    text = item.get("text") or item.get("caption") or item.get("content") or ""
    if isinstance(text, dict):
        text = text.get("text", "")
    user = item.get("user") or item.get("author") or {}
    handle = user.get("username", "") if isinstance(user, dict) else str(user or "")
    code = item.get("code") or item.get("shortcode") or ""
    url = item.get("url") or item.get("share_url") or ""
    if not url and code:
        url = f"https://www.threads.net/post/{code}"
    return normalize_document(
        source="scrape_creators:threads",
        record_id=str(item.get("id") or item.get("pk") or code or "") or None,
        title=f"Threads @{handle}" if handle else f"Threads: {query}",
        content=str(text or ""),
        url=url,
        timestamp=item.get("taken_at") or item.get("create_time") or item.get("created_at"),
        engagement=_sum_numbers(item.get("like_count"), item.get("reply_count"), item.get("repost_count"), item.get("quote_count")),
        raw_metadata={"platform": "threads", "query": query, "author": handle},
    )


def _normalize_reddit(item: dict[str, Any], query: str) -> NormalizedDocument:
    permalink = str(item.get("permalink") or "")
    url = f"https://www.reddit.com{permalink}" if permalink.startswith("/") else item.get("url") or ""
    subreddit = item.get("subreddit")
    if isinstance(subreddit, dict):
        subreddit = subreddit.get("name") or subreddit.get("display_name") or ""
    return normalize_document(
        source="scrape_creators:reddit",
        record_id=str(item.get("id") or item.get("name") or "") or None,
        title=item.get("title") or f"Reddit: {query}",
        content=item.get("selftext") or item.get("body") or "",
        url=url,
        timestamp=item.get("created_utc") or item.get("created_at"),
        engagement=_sum_numbers(item.get("score"), item.get("ups"), item.get("votes"), item.get("num_comments")),
        raw_metadata={"platform": "reddit", "query": query, "subreddit": subreddit},
    )


def _normalize_pinterest(item: dict[str, Any], query: str) -> NormalizedDocument:
    pinner = item.get("pinner") or item.get("creator") or item.get("user") or {}
    author = pinner.get("username", "") if isinstance(pinner, dict) else str(pinner or "")
    return normalize_document(
        source="scrape_creators:pinterest",
        record_id=str(item.get("id") or item.get("pin_id") or "") or None,
        title=item.get("title") or f"Pinterest: {query}",
        content=item.get("description") or "",
        url=item.get("link") or item.get("url") or "",
        timestamp=item.get("created_at"),
        engagement=_sum_numbers(item.get("save_count"), item.get("saves"), item.get("repin_count"), item.get("comment_count")),
        raw_metadata={"platform": "pinterest", "query": query, "author": author},
    )


def _sum_numbers(*values: Any) -> float:
    total = 0.0
    for value in values:
        try:
            total += float(value or 0)
        except (TypeError, ValueError):
            continue
    return total