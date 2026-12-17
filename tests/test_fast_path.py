import pytest

from omni_scraper.workflows.fast_path import FastPath


@pytest.mark.asyncio
async def test_fast_path_reports_unknown_source() -> None:
    result = await FastPath(["unknown-source"]).run("test", limit=1)

    assert result.documents == []
    assert result.errors
    assert result.errors[0].source == "unknown-source"