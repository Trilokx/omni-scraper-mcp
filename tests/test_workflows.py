"""Fast / Standard / Heavy paths and the escalation orchestrator, with mocks only."""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from typing import Any

import pytest

from omni_scraper.connectors.base import BaseConnector, UnsupportedQuery
from omni_scraper.pipelines.normalize import (
    ConnectorError,
    NormalizedDocument,
    ScrapeResult,
    normalize_document,
)
from omni_scraper.skills.browser_session import (
    BROWSER_EXTRA_HINT,
    BrowserSession,
    BrowserUnavailableError,
)
from omni_scraper.workflows import (
    escalation_orchestrator,
    fast_path,
    heavy_path,
    standard_path,
)
from omni_scraper.workflows.escalation_orchestrator import EscalationOrchestrator
from omni_scraper.workflows.fast_path import FastPath
from omni_scraper.workflows.heavy_path import HeavyPath
from omni_scraper.workflows.standard_path import StandardPath


def _doc(source: str, title: str, url: str = "") -> NormalizedDocument:
    return normalize_document(source=source, title=title, url=url or f"https://example.invalid/{title}", timestamp=1_700_000_000)


class StubConnector(BaseConnector):
    def __init__(self, name: str, documents: list[NormalizedDocument] | None = None, error: Exception | None = None) -> None:
        self.name = name
        self._documents = documents or []
        self._error = error
        self.closed = False

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        if self._error:
            raise self._error
        return self._documents

    async def close(self) -> None:
        self.closed = True


class RetryableError(RuntimeError):
    retryable = True


# --- Fast path -------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_fast_path_merges_dedupes_and_isolates_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    connectors = {
        "a": StubConnector("a", [_doc("dup", "same")]),
        "b": StubConnector("b", [_doc("dup", "same"), _doc("b", "other")]),
        "bad": StubConnector("bad", error=RetryableError("rate limited")),
    }
    monkeypatch.setattr(fast_path, "build_connector", lambda source: connectors[source])

    result = await FastPath(["a", "b", "bad", "a"]).run("q", limit=5)

    assert {d.title for d in result.documents} == {"same", "other"}
    assert len(result.documents) == 2
    assert [(e.source, e.retryable) for e in result.errors] == [("bad", True)]
    assert result.metadata["sources"] == ["a", "b", "bad"]
    assert all(c.closed for c in connectors.values())


# --- Heavy path ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_heavy_path_stops_at_first_provider_with_results(monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[str] = []

    def factory(name: str, docs: list[NormalizedDocument]) -> type[StubConnector]:
        class Provider(StubConnector):
            def __init__(self) -> None:
                super().__init__(name, docs)
                created.append(name)

        return Provider

    monkeypatch.setattr(heavy_path, "BrightDataConnector", factory("brightdata", [_doc("brightdata", "hit")]))
    monkeypatch.setattr("omni_scraper.connectors.apify_adapter.ApifyConnector", factory("apify", [_doc("apify", "never")]))

    result = await HeavyPath().run("q", limit=3)

    assert [d.title for d in result.documents] == ["hit"]
    assert created == ["brightdata"]


@pytest.mark.asyncio
async def test_heavy_path_reports_unsupported_and_unknown_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    class Unconfigured(StubConnector):
        def __init__(self) -> None:
            super().__init__("brightdata", error=UnsupportedQuery("no credentials configured"))

    monkeypatch.setattr(heavy_path, "BrightDataConnector", Unconfigured)

    result = await HeavyPath(["brightdata", "nonsense"]).run("q")

    assert result.documents == []
    messages = {e.source: e.message for e in result.errors}
    assert "no credentials" in messages["brightdata"]
    assert "Unknown heavy provider" in messages["nonsense"]


@pytest.mark.asyncio
async def test_heavy_path_marks_generic_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    class Failing(StubConnector):
        def __init__(self) -> None:
            super().__init__("brightdata", error=RetryableError("upstream 503"))

    monkeypatch.setattr(heavy_path, "BrightDataConnector", Failing)

    result = await HeavyPath(["brightdata"]).run("q")

    assert result.errors[0].retryable is True


# --- Standard path (browser mocked) -------------------------------------------------------------


class FakePage:
    def __init__(self, html: str) -> None:
        self._html = html
        self.visited: list[str] = []

    def on(self, event: str, handler: Any) -> None:
        self.event = event

    async def goto(self, url: str, **_: Any) -> None:
        self.visited.append(url)

    async def wait_for_timeout(self, _ms: int) -> None:
        return None

    async def content(self) -> str:
        return self._html


def _fake_session(page: FakePage) -> type:
    class FakeSession:
        def __init__(self, **_: Any) -> None:
            pass

        @asynccontextmanager
        async def page(self):  # type: ignore[no-untyped-def]
            yield page

    return FakeSession


@pytest.mark.asyncio
async def test_standard_path_parses_rendered_html(monkeypatch: pytest.MonkeyPatch) -> None:
    page = FakePage("<html><head><title>Example page</title></head><body><h1>Hello agent</h1><p>Body text.</p></body></html>")
    monkeypatch.setattr(standard_path, "BrowserSession", _fake_session(page))

    result = await StandardPath().run("standard:https://example.invalid/page")

    assert page.visited == ["https://example.invalid/page"]
    assert result.errors == []
    assert result.documents[0].source == "standard"
    assert "Hello agent" in (result.documents[0].title + result.documents[0].content)


@pytest.mark.asyncio
async def test_standard_path_rejects_non_urls() -> None:
    result = await StandardPath().run("not a url")

    assert result.documents == []
    assert "http(s) URL" in result.errors[0].message


@pytest.mark.asyncio
async def test_browser_route_without_extra_gives_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "playwright", None)
    monkeypatch.setitem(sys.modules, "playwright.async_api", None)

    with pytest.raises(BrowserUnavailableError) as caught:
        async with BrowserSession().page():
            pass  # pragma: no cover - never reached

    assert "omni-scraper-mcp[browser]" in str(caught.value)
    assert "playwright install chromium" in str(caught.value)

    result = await StandardPath().run("https://example.invalid/page")

    assert result.documents == []
    assert result.errors[0].message == BROWSER_EXTRA_HINT


def test_importing_the_package_does_not_import_playwright() -> None:
    import importlib

    for name in [m for m in sys.modules if m.startswith("omni_scraper.skills")]:
        del sys.modules[name]
    sys.modules.pop("playwright", None)
    importlib.import_module("omni_scraper.skills.network_intercept")
    importlib.import_module("omni_scraper.skills.browser_session")

    assert "playwright" not in sys.modules


# --- Orchestrator ----------------------------------------------------------------------------------


class _FakePath:
    calls: list[str]

    def __init__(self, calls: list[str], tag: str, documents: list[NormalizedDocument], errors: list[ConnectorError] | None = None) -> None:
        self.calls, self.tag, self.documents, self.errors = calls, tag, documents, errors or []

    async def run(self, query: str, *, limit: int = 25) -> ScrapeResult:
        self.calls.append(f"{self.tag}:{query}")
        return ScrapeResult(query=query, documents=self.documents, errors=self.errors)


def _patch_paths(monkeypatch: pytest.MonkeyPatch, calls: list[str], *, fast: list[NormalizedDocument], fast_errors: list[ConnectorError] | None = None) -> None:
    monkeypatch.setattr(escalation_orchestrator, "FastPath", lambda sources: _FakePath(calls, "fast", fast, fast_errors))
    monkeypatch.setattr(escalation_orchestrator, "StandardPath", lambda: _FakePath(calls, "standard", [_doc("standard", "page")]))
    monkeypatch.setattr(escalation_orchestrator, "HeavyPath", lambda: _FakePath(calls, "heavy", [_doc("brightdata", "heavy-hit")]))


@pytest.mark.asyncio
async def test_orchestrator_stays_on_fast_path_when_results_are_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    _patch_paths(monkeypatch, calls, fast=[_doc("hackernews", "ok")])

    result = await EscalationOrchestrator().run("mcp")

    assert calls == ["fast:mcp"]
    assert result.metadata["attempts"] == ["fast"]


@pytest.mark.asyncio
async def test_orchestrator_escalates_to_heavy_without_results(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    _patch_paths(monkeypatch, calls, fast=[])

    result = await EscalationOrchestrator().run("mcp")

    assert calls == ["fast:mcp", "heavy:mcp"]
    assert [d.title for d in result.documents] == ["heavy-hit"]


@pytest.mark.asyncio
async def test_orchestrator_escalates_on_retryable_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    _patch_paths(monkeypatch, calls, fast=[_doc("hackernews", "ok")], fast_errors=[ConnectorError(source="x", message="HTTP 429", retryable=True)])

    await EscalationOrchestrator().run("mcp")

    assert calls == ["fast:mcp", "heavy:mcp"]


@pytest.mark.asyncio
async def test_orchestrator_urls_use_standard_then_heavy(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    _patch_paths(monkeypatch, calls, fast=[_doc("hackernews", "ok")])

    result = await EscalationOrchestrator().run("https://example.invalid/a")

    assert calls == ["fast:https://example.invalid/a", "standard:https://example.invalid/a", "heavy:brightdata:https://example.invalid/a"]
    assert result.metadata["attempts"] == ["fast", "standard", "heavy"]


@pytest.mark.asyncio
async def test_orchestrator_flags_disable_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    _patch_paths(monkeypatch, calls, fast=[])

    await EscalationOrchestrator(allow_heavy=False, allow_standard=False).run("https://example.invalid/a")

    assert calls == ["fast:https://example.invalid/a"]


@pytest.mark.asyncio
async def test_orchestrator_force_heavy_skips_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    _patch_paths(monkeypatch, calls, fast=[_doc("hackernews", "ok")])

    result = await EscalationOrchestrator(force_heavy=True).run("mcp")

    assert calls == ["heavy:mcp"]
    assert "fast" not in result.metadata["attempts"]
