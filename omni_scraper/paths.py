"""Filesystem locations that work from a source checkout and from an installed wheel."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
CONFIG_DIR = PACKAGE_DIR / "config"

# A source checkout has pyproject.toml and tests/ next to the package; a wheel install does not.
_SOURCE_ROOT = PACKAGE_DIR.parent
_IS_SOURCE_CHECKOUT = (_SOURCE_ROOT / "pyproject.toml").exists() and (_SOURCE_ROOT / "tests").exists()


def vendor_dir() -> Path:
    """Return the directory that holds the vendored Last30Days tree."""

    bundled = PACKAGE_DIR / "vendor" / "last30days-skill"
    return bundled if bundled.exists() else _SOURCE_ROOT / "vendor" / "last30days-skill"


def user_config_dir() -> Path:
    """Directory for an optional per-user ``.env`` file."""

    override = os.getenv("OMNI_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    if sys.platform == "win32":
        base = os.getenv("APPDATA")
        return Path(base) / "omni-scraper" if base else Path.home() / "AppData" / "Roaming" / "omni-scraper"
    base = os.getenv("XDG_CONFIG_HOME")
    return (Path(base) if base else Path.home() / ".config") / "omni-scraper"


def data_dir() -> Path:
    """Writable directory for Last30Days config and memory."""

    override = os.getenv("OMNI_DATA_DIR")
    if override:
        return Path(override).expanduser()
    if _IS_SOURCE_CHECKOUT:
        return _SOURCE_ROOT / "data"
    if sys.platform == "win32":
        base = os.getenv("LOCALAPPDATA")
        return Path(base) / "omni-scraper" if base else Path.home() / "AppData" / "Local" / "omni-scraper"
    base = os.getenv("XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local" / "share") / "omni-scraper"


def env_files() -> tuple[str, ...]:
    """``.env`` candidates; later entries win: user config dir first, then the working directory."""

    return (str(user_config_dir() / ".env"), ".env")
