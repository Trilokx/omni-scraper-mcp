"""GitHub connector for repositories and pull requests."""

from __future__ import annotations

from collections.abc import Awaitable
from typing import Any

from omni_scraper.connectors.base import BaseConnector
from omni_scraper.connectors.http import HttpClient, get_settings
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document


class GitHubConnector(BaseConnector):
    """Search public repositories and pull requests through the GitHub API."""

    name = "github"
    repository_endpoint = "https://api.github.com/search/repositories"
    issue_endpoint = "https://api.github.com/search/issues"

    def __init__(self, client: HttpClient | None = None) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None

    @property
    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        token = get_settings().github_token
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        repository_limit = max(1, (limit + 1) // 2)
        pull_request_limit = max(0, limit - repository_limit)
        calls: list[Awaitable[Any]] = [
            self._client.get_json(
                self.repository_endpoint,
                params={
                    "q": query,
                    "sort": "updated",
                    "order": "desc",
                    "per_page": min(repository_limit, 100),
                },
                headers=self._headers,
            )
        ]
        if pull_request_limit:
            calls.append(
                self._client.get_json(
                    self.issue_endpoint,
                    params={
                        "q": f"{query} is:pr",
                        "sort": "updated",
                        "order": "desc",
                        "per_page": min(pull_request_limit, 100),
                    },
                    headers=self._headers,
                )
            )
        import asyncio

        results = await asyncio.gather(*calls, return_exceptions=True)
        documents: list[NormalizedDocument] = []
        for result in results:
            if isinstance(result, Exception):
                continue
            items = result.get("items", []) if isinstance(result, dict) else []
            for item in items:
                if not isinstance(item, dict):
                    continue
                if "full_name" in item:
                    documents.append(_normalize_repository(self.name, item))
                else:
                    documents.append(_normalize_pull_request(self.name, item))
        return documents[:limit]

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()


def _normalize_repository(source: str, item: dict[str, Any]) -> NormalizedDocument:
    return normalize_document(
        source=source,
        record_id=str(item.get("id") or item.get("full_name") or "") or None,
        title=item.get("full_name") or item.get("name"),
        content=item.get("description") or "",
        url=item.get("html_url"),
        timestamp=item.get("updated_at") or item.get("created_at"),
        engagement=(item.get("stargazers_count") or 0) + (item.get("forks_count") or 0),
        raw_metadata={
            "kind": "repository",
            "language": item.get("language"),
            "stars": item.get("stargazers_count"),
            "forks": item.get("forks_count"),
            "open_issues": item.get("open_issues_count"),
            "topics": item.get("topics", []),
        },
    )


def _normalize_pull_request(source: str, item: dict[str, Any]) -> NormalizedDocument:
    return normalize_document(
        source=source,
        record_id=str(item.get("id") or item.get("number") or "") or None,
        title=item.get("title") or f"Pull request #{item.get('number')}",
        content=item.get("body") or "",
        url=item.get("html_url"),
        timestamp=item.get("updated_at") or item.get("created_at"),
        engagement=(item.get("comments") or 0) + (item.get("reactions", {}) or {}).get("total_count", 0),
        raw_metadata={
            "kind": "pull_request",
            "state": item.get("state"),
            "repository_url": item.get("repository_url"),
            "labels": [label.get("name") for label in item.get("labels", []) if isinstance(label, dict)],
        },
    )