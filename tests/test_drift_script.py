"""scripts/check_provider_drift.py and snapshot building with a fake gateway (no network)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from omni_scraper.pipelines import provider_maintenance as pm
from omni_scraper.scripts import check_provider_drift, update_provider_snapshots

STAMP = "2026-01-01T00:00:00+00:00"


class FakeGateway:
    def __init__(self, tools: list[str] | None, *, fail: bool = False) -> None:
        self.tools = tools or []
        self.fail = fail

    async def list_tools(self, provider: str) -> dict[str, Any]:
        if self.fail:
            raise RuntimeError("missing credentials")
        return {"tools": [{"name": name} for name in self.tools]}


@pytest.fixture(autouse=True)
def _no_github(monkeypatch: pytest.MonkeyPatch) -> None:
    async def none(_repository: str | None) -> str | None:
        return None

    monkeypatch.setattr(pm, "_latest_github_commit", none)


def _write_snapshot(tmp_path: Path, tools: list[str], *, commit: str | None = None) -> Path:
    snapshot = pm.ProviderSnapshotFile(
        generated_at=STAMP,
        providers={
            "apify": pm.ProviderSnapshot(
                tool_count=len(tools),
                tool_names_sha256=pm.tool_catalog_hash([{"name": n} for n in tools]),
                upstream_commit=commit,
                checked_at=STAMP,
            )
        },
    )
    return pm.write_snapshots(snapshot, tmp_path / "snapshots.json")


class OneProviderRegistry:
    """Minimal stand-in for ProviderRegistry used by build_snapshot."""

    class _Provider:
        repository = "https://github.com/example/example"

        def __init__(self) -> None:
            self.endpoints = {"mcp": "https://mcp.example.invalid"}

    def __init__(self) -> None:
        self.providers = {"apify": self._Provider()}


@pytest.mark.asyncio
async def test_build_snapshot_records_catalog_and_marks_failures() -> None:
    ok = await pm.build_snapshot(registry=OneProviderRegistry(), gateway=FakeGateway(["a", "b"]))  # type: ignore[arg-type]
    failed = await pm.build_snapshot(registry=OneProviderRegistry(), gateway=FakeGateway(None, fail=True))  # type: ignore[arg-type]

    assert ok.providers["apify"].tool_count == 2
    assert ok.providers["apify"].catalog_available is True
    assert failed.providers["apify"].catalog_available is False
    assert failed.providers["apify"].tool_names_sha256 == ""


@pytest.mark.asyncio
async def test_check_drift_current_when_catalog_matches(tmp_path: Path) -> None:
    path = _write_snapshot(tmp_path, ["a", "b"])

    report = await pm.check_drift(snapshot_path=path, gateway=FakeGateway(["b", "a"]))  # type: ignore[arg-type]

    assert report["status"] == "current"
    assert report["results"][0]["status"] == "current"


@pytest.mark.asyncio
async def test_check_drift_reports_upstream_commit_change(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def new_commit(_repository: str | None) -> str | None:
        return "b" * 40

    monkeypatch.setattr(pm, "_latest_github_commit", new_commit)
    path = _write_snapshot(tmp_path, ["a"], commit="a" * 40)

    report = await pm.check_drift(snapshot_path=path, gateway=FakeGateway(["a"]))  # type: ignore[arg-type]

    assert report["status"] == "drift"
    assert any("upstream commit changed" in m for m in report["results"][0]["messages"])


@pytest.mark.asyncio
async def test_check_drift_missing_snapshot(tmp_path: Path) -> None:
    report = await pm.check_drift(snapshot_path=tmp_path / "nope.json", gateway=FakeGateway([]))  # type: ignore[arg-type]

    assert report["status"] == "missing-snapshot"


def test_load_snapshots_none_for_missing_file(tmp_path: Path) -> None:
    assert pm.load_snapshots(tmp_path / "nope.json") is None


@pytest.mark.asyncio
async def test_script_exit_codes(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    async def drifted(**_: object) -> dict[str, object]:
        return {"status": "drift", "drift_count": 1, "results": []}

    monkeypatch.setattr(check_provider_drift, "check_drift", drifted)
    monkeypatch.delenv("OMNI_DRIFT_STRICT", raising=False)
    assert await check_provider_drift.main() == 0

    monkeypatch.setenv("OMNI_DRIFT_STRICT", "1")
    assert await check_provider_drift.main() == 1
    assert '"drift"' in capsys.readouterr().out


@pytest.mark.asyncio
async def test_script_strict_mode_ignores_skipped_and_current(monkeypatch: pytest.MonkeyPatch) -> None:
    async def current(**_: object) -> dict[str, object]:
        return {"status": "current", "drift_count": 0, "results": []}

    monkeypatch.setattr(check_provider_drift, "check_drift", current)
    monkeypatch.setenv("OMNI_DRIFT_STRICT", "1")

    assert await check_provider_drift.main() == 0


@pytest.mark.asyncio
async def test_update_script_writes_snapshot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    target = tmp_path / "out" / "snapshots.json"
    snapshot = pm.ProviderSnapshotFile(
        generated_at=STAMP, providers={"apify": pm.ProviderSnapshot(tool_count=3, checked_at=STAMP)}
    )

    async def fake_build() -> pm.ProviderSnapshotFile:
        return snapshot

    monkeypatch.setattr(update_provider_snapshots, "build_snapshot", fake_build)
    monkeypatch.setattr(update_provider_snapshots, "DEFAULT_SNAPSHOT_PATH", target)

    await update_provider_snapshots.main()

    assert target.exists()
    assert "apify: tools=3" in capsys.readouterr().out
