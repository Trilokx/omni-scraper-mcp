"""Apify actor adapter for authorized, provider-managed scraping workloads."""

from __future__ import annotations

from typing import Any

from omni_scraper.connectors.base import BaseConnector, UnsupportedQuery
from omni_scraper.connectors.http import HttpClient, HttpRequestError, get_settings
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document


class ApifyConnector(BaseConnector):
    """Run an Apify actor and normalize its dataset items.

    The actor remains responsible for access controls and terms-of-service
    compliance. Use ``actor:<actor-id>|<query>`` to select an actor per call,
    or configure ``APIFY_ACTOR``.
    """

    name = "apify"
    base_url = "https://api.apify.com/v2"

    def __init__(self, client: HttpClient | None = None, *, actor_id: str | None = None) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None
        self.actor_id = actor_id

    @property
    def _auth_headers(self) -> dict[str, str]:
        token = get_settings().apify_api_token
        if not token:
            raise UnsupportedQuery("APIFY_API_TOKEN is not configured")
        return {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        actor_id, effective_query = self._resolve_actor(query)
        actor_path = actor_id.replace("/", "~")
        items = await self._client.request(
            "POST",
            f"{self.base_url}/acts/{actor_path}/run-sync-get-dataset-items",
            params={"timeout": 180, "limit": min(max(limit, 1), 100)},
            headers=self._auth_headers,
            json=_actor_input(actor_id, effective_query, limit),
        )
        payload = items.json()
        if not isinstance(payload, list):
            raise HttpRequestError("Apify returned an unexpected dataset payload")
        return [self._normalize(item, actor_id) for item in payload[:limit] if isinstance(item, dict)]

    async def verify_access(self) -> dict[str, Any]:
        """Return actor metadata and validate the configured API token."""

        actor_id = self.actor_id or get_settings().apify_actor
        response = await self._client.request(
            "GET",
            f"{self.base_url}/acts/{actor_id.replace('/', '~')}",
            headers=self._auth_headers,
        )
        payload = response.json()
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict):
            raise HttpRequestError("Apify actor metadata was not available")
        return data

    def _resolve_actor(self, query: str) -> tuple[str, str]:
        if query.startswith("actor:"):
            selected, separator, effective_query = query[len("actor:") :].partition("|")
            if selected and separator and effective_query:
                return selected, effective_query
        configured = self.actor_id or get_settings().apify_actor
        if configured:
            return configured, query
        raise UnsupportedQuery(
            "Apify requires actor:<actor-id>|<query> or an APIFY_ACTOR setting"
        )

    def _normalize(self, item: dict[str, Any], actor_id: str) -> NormalizedDocument:
        if _is_google_places_actor(actor_id):
            return _normalize_google_place(item)
        return normalize_document(
            source=self.name,
            record_id=str(item.get("id") or item.get("url") or "") or None,
            title=item.get("title") or item.get("name") or "Apify result",
            content=item.get("text") or item.get("description") or item.get("content") or "",
            url=item.get("url") or item.get("link") or "",
            timestamp=item.get("timestamp") or item.get("createdAt") or item.get("created_at"),
            engagement=item.get("engagement") or item.get("likes") or item.get("views") or 0,
            raw_metadata={"actor_item": item},
        )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()


def _actor_input(actor_id: str, query: str, limit: int) -> dict[str, Any]:
    if _is_google_places_actor(actor_id):
        return {
            "searchStringsArray": [query],
            "maxCrawledPlacesPerSearch": min(max(limit, 1), 100),
            "language": "en",
            "skipClosedPlaces": True,
        }
    return {"query": query, "limit": min(max(limit, 1), 100)}


def _is_google_places_actor(actor_id: str) -> bool:
    normalized = actor_id.casefold().replace("/", "~")
    return "google-places" in normalized or "crawler-google-places" in normalized


def _normalize_google_place(item: dict[str, Any]) -> NormalizedDocument:
    name = item.get("title") or item.get("name") or "Google Maps place"
    website = item.get("website") or ""
    maps_url = item.get("url") or ""
    address = item.get("address") or ""
    category = item.get("categoryName") or item.get("category") or ""
    rating = item.get("totalScore") or item.get("rating")
    review_count = item.get("reviewsCount") or item.get("reviewCount") or 0
    content = "\n".join(part for part in (category, address) if part)
    return normalize_document(
        source="apify:google_maps",
        record_id=str(item.get("placeId") or item.get("cid") or maps_url or "") or None,
        title=name,
        content=content,
        url=website or maps_url,
        timestamp=item.get("scrapedAt") or item.get("createdAt"),
        engagement=review_count,
        raw_metadata={
            "actor": "compass/crawler-google-places",
            "website": website,
            "phone": item.get("phone") or item.get("phoneUnformatted"),
            "google_rating": rating,
            "review_count": review_count,
            "address": address,
            "category": category,
            "google_maps_url": maps_url,
            "search_string": item.get("searchString"),
        },
    )