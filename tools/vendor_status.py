"""Compare the vendored Last30Days commit with upstream (maintainer tool, stdlib only).

Usage: python tools/vendor_status.py
Reads ``vendor/last30days-skill/VENDORED.md`` and asks the public GitHub API for the
upstream default-branch head and latest release. It never modifies the tree.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDORED = ROOT / "vendor" / "last30days-skill" / "VENDORED.md"
API = "https://api.github.com/repos/mvanhorn/last30days-skill"


def parse_vendored(text: str) -> dict[str, str]:
    """Extract ``Commit`` and ``Version`` from VENDORED.md."""

    found: dict[str, str] = {}
    for key in ("Commit", "Version"):
        match = re.search(rf"^- {key}:\s*`?([0-9A-Za-z.\-]+)`?\s*$", text, re.MULTILINE)
        if match:
            found[key.lower()] = match.group(1)
    return found


def _get(path: str) -> dict[str, object]:
    request = urllib.request.Request(f"{API}{path}", headers={"Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        payload: dict[str, object] = json.load(response)
        return payload


def main() -> int:
    vendored = parse_vendored(VENDORED.read_text(encoding="utf-8"))
    print(f"vendored: version={vendored.get('version')} commit={vendored.get('commit')}")
    head = _get("/commits/main")
    release = _get("/releases/latest")
    print(f"upstream: release={release.get('tag_name')} head={head.get('sha')}")
    if vendored.get("commit") == head.get("sha"):
        print("status: up to date")
        return 0
    print("status: upstream has moved; see docs/MAINTENANCE.md for the update procedure")
    return 0


if __name__ == "__main__":
    sys.exit(main())
