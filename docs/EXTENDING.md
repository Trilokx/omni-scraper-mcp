# Adding a connector

A connector is a small async class that returns `NormalizedDocument`s.

```python
# connectors/example_source.py
from __future__ import annotations

from connectors.base import BaseConnector
from connectors.http import HttpClient
from pipelines.normalize import NormalizedDocument, normalize_document


class ExampleConnector(BaseConnector):
    name = "example"

    def __init__(self, client: HttpClient | None = None) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        payload = await self._client.get_json("https://example.invalid/api/search", params={"q": query})
        return [
            normalize_document(
                source=self.name,
                record_id=item["id"],
                title=item["title"],
                content=item.get("summary", ""),
                url=item["url"],
                timestamp=item.get("published"),
                raw_metadata={"origin": "example"},
            )
            for item in payload.get("items", [])[:limit]
        ]

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()
```

Steps:

1. Add the file under `connectors/` and register it in `connectors/registry.py` (`CONNECTOR_FACTORIES`).
2. Accept an injectable `HttpClient` so tests can mock the network. Raise `UnsupportedQuery` for queries the source cannot represent.
3. Add a test with a fake client (see `tests/test_config.py` and `tests/test_scrape_creators.py`). Tests must not use the network or real keys.
4. Document the source in `docs/CONNECTORS.md`: key requirement, limits and terms-of-service notes.
5. Read credentials from `connectors/http.py::RuntimeSettings` and add an empty placeholder to `.env.example`.

Run `uv run pytest -q`, `uv run ruff check .` and `uv run mypy .` before opening a PR.
