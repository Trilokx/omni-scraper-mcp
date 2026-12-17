"""Refresh the committed provider-catalog snapshot."""

from __future__ import annotations

import asyncio
from pathlib import Path

from omni_scraper.pipelines.provider_maintenance import (
    DEFAULT_SNAPSHOT_PATH,
    build_snapshot,
    write_snapshots,
)


async def main() -> None:
    snapshot = await build_snapshot()
    path = write_snapshots(snapshot, Path(DEFAULT_SNAPSHOT_PATH))
    print(f"Wrote {path}")
    for provider, item in snapshot.providers.items():
        print(f"{provider}: tools={item.tool_count} commit={item.upstream_commit or 'none'}")


if __name__ == "__main__":
    asyncio.run(main())