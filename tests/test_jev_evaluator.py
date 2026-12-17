import pytest

from omni_scraper.pipelines.jev_evaluator import JevEvaluator
from omni_scraper.pipelines.normalize import normalize_document


@pytest.mark.asyncio
async def test_market_opportunity_preset_scores_commercial_pain() -> None:
    evaluator = JevEvaluator(preset_name="market_opportunity_scanner")
    document = normalize_document(
        source="test",
        title="Manual process is too expensive",
        content="Our team wastes time on a manual workaround and is looking for automation.",
        timestamp="2026-09-20T10:00:00Z",
        engagement=20,
    )

    result = evaluator._evaluate_local(document)

    assert result.raw_score >= 10
    assert result.signals
    assert result.recommended_action in {"review", "prioritize"}


@pytest.mark.asyncio
async def test_negative_signals_reduce_score() -> None:
    evaluator = JevEvaluator(preset_name="market_opportunity_scanner")
    document = normalize_document(
        source="test",
        title="No budget student project",
        content="Just curious and no budget.",
        timestamp="2026-09-20T10:00:00Z",
    )

    result = evaluator._evaluate_local(document)

    assert result.raw_score < 0
    assert result.recommended_action == "archive"