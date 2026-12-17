import pytest

from omni_scraper.pipelines.jev_evaluator import JevEvaluator
from omni_scraper.pipelines.normalize import normalize_document


class FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def json(self) -> dict[str, object]:
        return self.payload


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def request(self, method: str, url: str, **kwargs: object) -> FakeResponse:
        self.calls.append({"method": method, "url": url, **kwargs})
        return FakeResponse(
            {
                "model": "typesafe/jev-test",
                "answers": {
                    "problem_probability": {"type": "noul", "noul": 0.9},
                    "pain_point": {
                        "type": "choice",
                        "choice": "Acute pain",
                        "confidence": 0.8,
                    },
                    "commercial_fit": {
                        "type": "score",
                        "score": 6,
                        "confidence": 0.85,
                    },
                },
                "usage": {"input_tokens": 100, "output_tokens": 20},
            }
        )


@pytest.mark.asyncio
async def test_openrouter_jev_decisions_are_normalized() -> None:
    client = FakeClient()
    evaluator = JevEvaluator(client=client)  # type: ignore[arg-type]
    document = normalize_document(
        source="test",
        title="Manual process is expensive",
        content="The team needs automation.",
        timestamp="2026-09-20T10:00:00Z",
    )

    result = await evaluator._evaluate_openrouter(
        document,
        "https://openrouter.ai/api",
        "test-key",
        "typesafe/jev-1.13",
    )

    assert result.evaluator == "openrouter:typesafe"
    assert result.score == 66.67
    assert result.pain_point == "Acute pain"
    assert result.model == "typesafe/jev-test"
    assert client.calls[0]["url"] == "https://openrouter.ai/api/alpha/decisions"