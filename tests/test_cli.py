"""CLI behaviour with a fake orchestrator: parsing, rendering, exit codes."""

from __future__ import annotations

import json
from typing import ClassVar

import pytest

from omni_scraper import cli
from omni_scraper.pipelines.normalize import (
    ConnectorError,
    ScrapeResult,
    normalize_document,
)


def _result(*, documents: bool = True, errors: bool = False) -> ScrapeResult:
    docs = [normalize_document(source="hackernews", title="MCP launch", url="https://example.invalid/mcp", timestamp=1_700_000_000)] if documents else []
    errs = [ConnectorError(source="github", message="HTTP 500")] if errors else []
    return ScrapeResult(query="mcp", documents=docs, errors=errs, metadata={"attempts": ["fast"]})


class FakeOrchestrator:
    last_kwargs: ClassVar[dict[str, object]] = {}
    result: ClassVar[ScrapeResult] = _result()

    def __init__(self, **kwargs: object) -> None:
        FakeOrchestrator.last_kwargs = kwargs

    async def run(self, query: str, *, limit: int = 25) -> ScrapeResult:
        FakeOrchestrator.last_kwargs["limit"] = limit
        return FakeOrchestrator.result


@pytest.fixture
def fake_orchestrator(monkeypatch: pytest.MonkeyPatch) -> type[FakeOrchestrator]:
    FakeOrchestrator.result = _result()
    monkeypatch.setattr(cli, "EscalationOrchestrator", FakeOrchestrator)
    return FakeOrchestrator


def test_sources_lists_free_sources(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["sources"]) == 0

    out = capsys.readouterr().out
    for name in ("hackernews", "arxiv", "github", "rss"):
        assert name in out


def test_presets_lists_names(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["presets"]) == 0

    assert "market_opportunity_scanner" in capsys.readouterr().out


def test_providers_prints_json_manifest(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["providers"]) == 0

    assert "brightdata" in capsys.readouterr().out.lower()


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        cli.main(["--version"])

    assert caught.value.code == 0
    assert "omni-scraper" in capsys.readouterr().out


def test_command_is_required() -> None:
    with pytest.raises(SystemExit) as caught:
        cli.main([])

    assert caught.value.code == 2


def test_run_json_output_without_evaluation(fake_orchestrator: type[FakeOrchestrator], capsys: pytest.CaptureFixture[str]) -> None:
    code = cli.main(["run", "--query", "mcp", "--sources", "hackernews, arxiv", "--limit", "3", "--no-evaluate", "--no-heavy", "--format", "json"])

    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["evaluation"] is None
    assert payload["scrape"]["documents"][0]["title"] == "MCP launch"
    assert fake_orchestrator.last_kwargs["sources"] == ["hackernews", "arxiv"]
    assert fake_orchestrator.last_kwargs["allow_heavy"] is False
    assert fake_orchestrator.last_kwargs["allow_standard"] is True
    assert fake_orchestrator.last_kwargs["limit"] == 3


def test_run_table_output(fake_orchestrator: type[FakeOrchestrator], capsys: pytest.CaptureFixture[str]) -> None:
    FakeOrchestrator.result = _result(errors=True)

    code = cli.main(["run", "--query", "mcp", "--no-evaluate"])

    out = capsys.readouterr().out
    assert code == 0
    assert "MCP launch" in out
    assert "documents=1 errors=1" in out
    assert "HTTP 500" in out


def test_run_exit_code_is_one_when_everything_failed(fake_orchestrator: type[FakeOrchestrator]) -> None:
    FakeOrchestrator.result = _result(documents=False, errors=True)

    assert cli.main(["run", "--query", "mcp", "--no-evaluate"]) == 1


def test_run_clamps_limit_to_at_least_one(fake_orchestrator: type[FakeOrchestrator]) -> None:
    cli.main(["run", "--query", "mcp", "--no-evaluate", "--limit", "0"])

    assert fake_orchestrator.last_kwargs["limit"] == 1


def test_provider_drift_command_uses_check_drift(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    async def fake_drift() -> dict[str, object]:
        return {"status": "current", "drift_count": 0}

    monkeypatch.setattr(cli, "_provider_drift", fake_drift)

    assert cli.main(["provider-drift"]) == 0
    assert "current" in capsys.readouterr().out
