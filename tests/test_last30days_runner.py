import pytest

from omni_scraper.connectors.public_sources.runner import (
    Last30DaysConnector,
    _parse_json_output,
)


def test_parse_json_output_extracts_report_from_text() -> None:
    payload = _parse_json_output('progress line\n{"clusters": [{"title": "x"}]}\nfooter')

    assert payload["clusters"][0]["title"] == "x"


class FakeRunner:
    async def run(self, query: str, **kwargs: object) -> dict[str, object]:
        return {
            "clusters": [
                {
                    "title": "AI agents in production",
                    "summary": "Teams report integration and evaluation problems.",
                    "sources": ["reddit", "github"],
                    "engagement_total": 42,
                }
            ]
        }


@pytest.mark.asyncio
async def test_last30days_connector_normalizes_clusters() -> None:
    connector = Last30DaysConnector(runner=FakeRunner())  # type: ignore[arg-type]

    documents = await connector.fetch("AI agents", limit=5)

    assert len(documents) == 1
    assert documents[0].source == "last30days:reddit,github"
    assert documents[0].metrics.engagement == 42