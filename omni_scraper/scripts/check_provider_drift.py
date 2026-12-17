"""Check live provider catalogs against the committed snapshot."""

from __future__ import annotations

import asyncio
import json
import os

from omni_scraper.pipelines.provider_maintenance import check_drift


async def main() -> int:
    report = await check_drift()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if report.get("status") in {"missing-snapshot", "drift"} and os.getenv("OMNI_DRIFT_STRICT") == "1":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
