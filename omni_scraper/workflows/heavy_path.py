"""Level 3 workflow: provider-managed heavy retrieval."""

from __future__ import annotations

from collections.abc import Iterable

from omni_scraper.connectors.base import BaseConnector, UnsupportedQuery
from omni_scraper.connectors.brightdata_adapter import BrightDataConnector
from omni_scraper.pipelines.normalize import ConnectorError, ScrapeResult


class HeavyPath:
    """Route authorized retrieval to Bright Data or an Apify actor."""

    def __init__(self, providers: Iterable[str] = ("brightdata", "apify")) -> None:
        self.providers = tuple(dict.fromkeys(provider.casefold() for provider in providers))

    async def run(self, query: str, *, limit: int = 25) -> ScrapeResult:
        documents = []
        errors: list[ConnectorError] = []
        for provider in self.providers:
            connector: BaseConnector
            if provider == "brightdata":
                connector = BrightDataConnector()
            elif provider == "apify":
                from omni_scraper.connectors.apify_adapter import ApifyConnector

                connector = ApifyConnector()
            else:
                errors.append(ConnectorError(source=provider, message=f"Unknown heavy provider: {provider}"))
                continue
            try:
                result = await connector.fetch(query, limit)
                documents.extend(result)
                if result:
                    break
            except UnsupportedQuery as exc:
                errors.append(ConnectorError(source=provider, message=str(exc)))
            except Exception as exc:  # noqa: BLE001 - provider boundary isolates failures
                errors.append(
                    ConnectorError(
                        source=provider,
                        message=str(exc),
                        retryable=bool(getattr(exc, "retryable", False)),
                    )
                )
            finally:
                await connector.close()
        return ScrapeResult(
            query=query,
            documents=documents[:limit],
            errors=errors,
            metadata={"workflow": "heavy", "providers": list(self.providers)},
        )