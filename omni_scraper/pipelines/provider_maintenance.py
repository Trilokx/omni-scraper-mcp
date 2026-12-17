"""Provider catalog snapshots and drift detection."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from omni_scraper.connectors.http import HttpClient, get_settings
from omni_scraper.paths import CONFIG_DIR
from omni_scraper.pipelines.provider_gateway import ProviderGateway
from omni_scraper.pipelines.provider_registry import (
    ProviderRegistry,
    load_provider_registry,
)

DEFAULT_SNAPSHOT_PATH = CONFIG_DIR / "provider_snapshots.json"


class ProviderSnapshot(BaseModel):
    """One observed provider state used for drift comparison."""

    tool_count: int = 0
    tool_names_sha256: str = ""
    upstream_commit: str | None = None
    checked_at: str
    endpoints: dict[str, str] = Field(default_factory=dict)
    catalog_available: bool = True


class ProviderSnapshotFile(BaseModel):
    """Committed snapshot file."""

    generated_at: str
    providers: dict[str, ProviderSnapshot]


class DriftItem(BaseModel):
    """Drift result for one provider."""

    provider: str
    status: str
    messages: list[str] = Field(default_factory=list)
    expected: dict[str, Any] = Field(default_factory=dict)
    actual: dict[str, Any] = Field(default_factory=dict)


def tool_catalog_hash(tools: list[dict[str, Any]]) -> str:
    """Hash a stable sorted tool-name catalog."""

    names = "\n".join(sorted(str(tool.get("name", "")) for tool in tools))
    return hashlib.sha256(names.encode("utf-8")).hexdigest()


def load_snapshots(path: str | Path = DEFAULT_SNAPSHOT_PATH) -> ProviderSnapshotFile | None:
    """Load snapshots when present, otherwise return ``None``."""

    snapshot_path = Path(path)
    if not snapshot_path.exists():
        return None
    return ProviderSnapshotFile.model_validate_json(snapshot_path.read_text(encoding="utf-8"))


def write_snapshots(snapshot: ProviderSnapshotFile, path: str | Path = DEFAULT_SNAPSHOT_PATH) -> Path:
    """Persist snapshots atomically enough for a maintenance script."""

    snapshot_path = Path(path)
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot_path.write_text(
        snapshot.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    return snapshot_path


async def build_snapshot(
    *,
    registry: ProviderRegistry | None = None,
    gateway: ProviderGateway | None = None,
) -> ProviderSnapshotFile:
    """Build a fresh provider snapshot without writing it."""

    registry = registry or load_provider_registry()
    gateway = gateway or ProviderGateway(registry)
    checked_at = datetime.now(tz=UTC).isoformat()
    providers: dict[str, ProviderSnapshot] = {}
    for provider_id, provider in registry.providers.items():
        tools: list[dict[str, Any]] = []
        catalog_available = True
        try:
            tools = (await gateway.list_tools(provider_id))["tools"]
        except Exception:  # noqa: BLE001 - maintenance probe boundary
            catalog_available = False
        providers[provider_id] = ProviderSnapshot(
            tool_count=len(tools),
            tool_names_sha256=tool_catalog_hash(tools) if tools else "",
            upstream_commit=await _latest_github_commit(provider.repository),
            checked_at=checked_at,
            endpoints=provider.endpoints,
            catalog_available=catalog_available,
        )
    return ProviderSnapshotFile(generated_at=checked_at, providers=providers)


async def check_drift(
    *,
    snapshot_path: str | Path = DEFAULT_SNAPSHOT_PATH,
    gateway: ProviderGateway | None = None,
) -> dict[str, Any]:
    """Compare live provider catalogs and upstream commits with the committed snapshot."""

    snapshot = load_snapshots(snapshot_path)
    if snapshot is None:
        return {
            "status": "missing-snapshot",
            "message": f"No snapshot found at {snapshot_path}. Run the update script first.",
        }
    gateway = gateway or ProviderGateway()
    actual = await build_snapshot(gateway=gateway)
    results: list[DriftItem] = []
    for provider_id, expected in snapshot.providers.items():
        observed = actual.providers.get(provider_id)
        if observed is None:
            results.append(DriftItem(provider=provider_id, status="missing-live", messages=["Provider missing from live registry"]))
            continue
        messages: list[str] = []
        skipped = not observed.catalog_available
        if not skipped:
            if expected.tool_count != observed.tool_count:
                messages.append(f"tool count changed: {expected.tool_count} -> {observed.tool_count}")
            if expected.tool_names_sha256 != observed.tool_names_sha256:
                messages.append("tool catalog hash changed")
        if expected.upstream_commit and observed.upstream_commit and expected.upstream_commit != observed.upstream_commit:
            messages.append(f"upstream commit changed: {expected.upstream_commit[:10]} -> {observed.upstream_commit[:10]}")
        status = "drift" if messages else "skipped" if skipped else "current"
        if skipped:
            messages.append("tool catalog unavailable (missing credentials or network); catalog not compared")
        results.append(
            DriftItem(
                provider=provider_id,
                status=status,
                messages=messages,
                expected=expected.model_dump(mode="json"),
                actual=observed.model_dump(mode="json"),
            )
        )
    drift_count = sum(1 for item in results if item.status == "drift")
    return {
        "status": "drift" if drift_count else "current",
        "checked_at": actual.generated_at,
        "drift_count": drift_count,
        "results": [item.model_dump(mode="json") for item in results],
    }


async def _latest_github_commit(repository: str | None) -> str | None:
    if not repository or "github.com/" not in repository:
        return None
    repo_path = repository.split("github.com/", 1)[1].strip("/")
    repo_path = repo_path.removesuffix(".git")
    url = f"https://api.github.com/repos/{repo_path}/commits"
    headers = {"Accept": "application/vnd.github+json"}
    token = get_settings().github_token
    if token:
        headers["Authorization"] = f"Bearer {token}"
    client = HttpClient()
    try:
        payload = await client.get_json(url, params={"per_page": 1}, headers=headers)
    except Exception:  # noqa: BLE001 - maintenance probe boundary
        return None
    finally:
        await client.close()
    if isinstance(payload, list) and payload and isinstance(payload[0], dict):
        return str(payload[0].get("sha") or "") or None
    return None
