from __future__ import annotations

from pathlib import Path

import pytest

from omni_scraper import paths


def test_bundled_config_exists() -> None:
    for name in ("routing_rules.json", "provider_registry.json", "jev_presets.json", "provider_snapshots.json"):
        assert (paths.CONFIG_DIR / name).is_file()


def test_vendored_engine_is_found() -> None:
    engine = paths.vendor_dir() / "skills" / "last30days" / "scripts" / "last30days.py"

    assert engine.is_file()


def test_data_and_config_dirs_can_be_overridden(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("OMNI_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("OMNI_CONFIG_DIR", str(tmp_path / "c"))

    assert paths.data_dir() == tmp_path / "d"
    assert paths.env_files()[0] == str(tmp_path / "c" / ".env")
