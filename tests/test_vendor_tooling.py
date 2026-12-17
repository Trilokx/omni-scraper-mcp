"""The vendored tree is documented and the maintainer tool can read its metadata."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_tool():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("vendor_status", ROOT / "tools" / "vendor_status.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_vendored_md_has_commit_and_version() -> None:
    parsed = _load_tool().parse_vendored((ROOT / "vendor" / "last30days-skill" / "VENDORED.md").read_text(encoding="utf-8"))

    assert len(parsed["commit"]) == 40
    assert parsed["version"].count(".") == 2


def test_notices_name_every_bundled_license() -> None:
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")

    for license_file in ROOT.joinpath("vendor").rglob("LICENSE"):
        assert str(license_file.relative_to(ROOT)).replace("\\", "/") in notices
