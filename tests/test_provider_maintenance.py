from omni_scraper.pipelines.provider_maintenance import (
    load_snapshots,
    tool_catalog_hash,
)


def test_tool_catalog_hash_is_order_independent() -> None:
    first = tool_catalog_hash([{"name": "b"}, {"name": "a"}])
    second = tool_catalog_hash([{"name": "a"}, {"name": "b"}])

    assert first == second


def test_provider_snapshot_exists_and_tracks_core_providers() -> None:
    snapshot = load_snapshots()

    assert snapshot is not None
    assert {"brightdata", "apify", "scrapecreators", "last30days"} <= set(snapshot.providers)


def _snapshot_file(tmp_path, *, count: int, digest: str):
    from omni_scraper.pipelines.provider_maintenance import (
        ProviderSnapshot,
        ProviderSnapshotFile,
        write_snapshots,
    )

    snap = ProviderSnapshotFile(
        generated_at="2026-01-01T00:00:00+00:00",
        providers={
            "apify": ProviderSnapshot(
                tool_count=count, tool_names_sha256=digest, checked_at="2026-01-01T00:00:00+00:00"
            )
        },
    )
    return write_snapshots(snap, tmp_path / "snap.json")


def test_check_drift_skips_providers_without_a_catalog(tmp_path, monkeypatch) -> None:
    import asyncio

    from omni_scraper.pipelines import provider_maintenance as pm

    class NoCredentialsGateway:
        async def list_tools(self, provider: str) -> dict:
            raise RuntimeError("missing credentials")

    async def no_commit(_repository):
        return None

    monkeypatch.setattr(pm, "_latest_github_commit", no_commit)
    path = _snapshot_file(tmp_path, count=12, digest="abc")

    report = asyncio.run(pm.check_drift(snapshot_path=path, gateway=NoCredentialsGateway()))  # type: ignore[arg-type]

    assert report["status"] == "current"
    assert report["results"][0]["status"] == "skipped"


def test_check_drift_detects_catalog_change(tmp_path, monkeypatch) -> None:
    import asyncio

    from omni_scraper.pipelines import provider_maintenance as pm

    class Gateway:
        async def list_tools(self, provider: str) -> dict:
            return {"tools": [{"name": "only-tool"}]}

    async def no_commit(_repository):
        return None

    monkeypatch.setattr(pm, "_latest_github_commit", no_commit)
    path = _snapshot_file(tmp_path, count=12, digest="abc")

    report = asyncio.run(pm.check_drift(snapshot_path=path, gateway=Gateway()))  # type: ignore[arg-type]

    assert report["status"] == "drift"
