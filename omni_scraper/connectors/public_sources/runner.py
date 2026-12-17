"""Subprocess adapter for the vendored Last30Days research engine."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from omni_scraper.connectors.base import BaseConnector
from omni_scraper.connectors.http import get_settings
from omni_scraper.paths import data_dir, vendor_dir
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document

DEFAULT_ENGINE = vendor_dir() / "skills" / "last30days" / "scripts" / "last30days.py"


class Last30DaysError(RuntimeError):
    """Raised when the vendored Last30Days engine fails."""


class Last30DaysRunner:
    """Run the vendored engine headlessly and parse its agent JSON output."""

    def __init__(
        self,
        *,
        python_executable: str | None = None,
        engine_path: str | Path | None = None,
    ) -> None:
        settings = get_settings()
        self.python_executable = python_executable or settings.last30days_python
        self.engine_path = Path(engine_path or settings.last30days_engine or DEFAULT_ENGINE)
        self.config_dir = Path(
            settings.last30days_config_dir or data_dir() / "last30days" / "config"
        )
        self.memory_dir = Path(
            settings.last30days_memory_dir or data_dir() / "last30days" / "memory"
        )

    async def run(
        self,
        query: str,
        *,
        days: int = 30,
        search: str | None = None,
        depth: str = "quick",
        max_results: int = 50,
        include_sources: Sequence[str] | None = None,
        exclude_sources: Sequence[str] | None = None,
        allow_browser_cookies: bool = False,
        store: bool = False,
        mock: bool = False,
        extra_args: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Execute Last30Days with the vendored engine and return its JSON report."""

        command = self._command(
            query,
            days=days,
            search=search,
            depth=depth,
            max_results=max_results,
            allow_browser_cookies=allow_browser_cookies,
            store=store,
            mock=mock,
            extra_args=extra_args or (),
        )
        env = self._environment(include_sources=include_sources, exclude_sources=exclude_sources)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        completed = await asyncio.to_thread(_run_subprocess, command, env)
        if completed.returncode != 0:
            raise Last30DaysError(
                f"Last30Days exited with {completed.returncode}: "
                f"{completed.stderr[-1200:] or completed.stdout[-1200:]}"
            )
        return _parse_json_output(completed.stdout)

    async def diagnose(self) -> dict[str, Any]:
        """Return Last30Days provider and source diagnostics as JSON."""

        command = [*self._python_command(), str(self.engine_path), "--diagnose", "--emit=json"]
        env = self._environment(include_sources=None, exclude_sources=None)
        completed = await asyncio.to_thread(_run_subprocess, command, env)
        if completed.returncode != 0:
            raise Last30DaysError(
                f"Last30Days diagnose exited with {completed.returncode}: "
                f"{completed.stderr[-1200:] or completed.stdout[-1200:]}"
            )
        return _parse_json_output(completed.stdout)

    async def preflight(self) -> dict[str, Any]:
        """Return the engine's safe permission preflight as JSON."""

        command = [
            *self._python_command(),
            str(self.engine_path),
            "--preflight",
            f"--preflight-report-on-save-dir={self.memory_dir}",
            "--emit=json",
        ]
        env = self._environment(include_sources=None, exclude_sources=None)
        completed = await asyncio.to_thread(_run_subprocess, command, env)
        if completed.returncode != 0:
            raise Last30DaysError(
                f"Last30Days preflight exited with {completed.returncode}: "
                f"{completed.stderr[-1200:] or completed.stdout[-1200:]}"
            )
        return _parse_json_output(completed.stdout)

    def _command(
        self,
        query: str,
        *,
        days: int,
        search: str | None,
        depth: str,
        max_results: int,
        allow_browser_cookies: bool,
        store: bool,
        mock: bool,
        extra_args: Sequence[str],
    ) -> list[str]:
        if not self.engine_path.exists():
            raise Last30DaysError(f"Last30Days engine not found: {self.engine_path}")
        command = [
            *self._python_command(),
            str(self.engine_path),
            query,
            "--emit=json",
            "--json-profile=agent",
            f"--days={max(1, min(days, 365))}",
            f"--max-results={max(1, min(max_results, 500))}",
        ]
        if search:
            command.append(f"--search={search}")
        if depth == "deep":
            command.append("--deep")
        elif depth == "quick":
            command.append("--quick")
        if store:
            command.append("--store")
        if mock:
            command.append("--mock")
        if not allow_browser_cookies:
            command.append("--no-browser-cookies")
        command.extend(extra_args)
        return command

    def _python_command(self) -> list[str]:
        if self.python_executable:
            return [self.python_executable]
        candidates: list[list[str]] = [["python3.13"], ["python3.12"], ["python3"]]
        if os.name == "nt":
            candidates = [["py", "-3.13"], ["py", "-3.12"], *candidates]
        for candidate in candidates:
            if shutil.which(candidate[0]):
                return candidate
        raise Last30DaysError(
            "No Python 3.12+ interpreter found. Set LAST30DAYS_PYTHON to its executable path."
        )

    def _environment(
        self,
        *,
        include_sources: Sequence[str] | None,
        exclude_sources: Sequence[str] | None,
    ) -> dict[str, str]:
        env = dict(os.environ)
        brightdata_token = env.get("BRIGHTDATA_API_KEY") or env.get("BRIGHTDATA_API_TOKEN")
        if brightdata_token:
            env["BRIGHTDATA_API_KEY"] = brightdata_token
        env["LAST30DAYS_CONFIG_DIR"] = str(self.config_dir)
        env["LAST30DAYS_MEMORY_DIR"] = str(self.memory_dir)
        env.setdefault("LAST30DAYS_REASONING_PROVIDER", "openrouter")
        if include_sources:
            env["INCLUDE_SOURCES"] = ",".join(include_sources)
        if exclude_sources:
            env["EXCLUDE_SOURCES"] = ",".join(exclude_sources)
        return env


class Last30DaysConnector(BaseConnector):
    """Expose Last30Days report clusters as normalized documents."""

    name = "last30days"

    def __init__(self, runner: Last30DaysRunner | None = None) -> None:
        self.runner = runner or Last30DaysRunner()

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        report = await self.runner.run(
            query,
            depth="quick",
            max_results=max(limit, 25),
            store=False,
        )
        clusters = report.get("clusters") or []
        documents: list[NormalizedDocument] = []
        for index, cluster in enumerate(clusters[:limit]):
            if not isinstance(cluster, dict):
                continue
            sources = cluster.get("sources") or []
            source_label = (
                "last30days:" + ",".join(str(item) for item in sources)
                if isinstance(sources, list)
                else "last30days"
            )
            documents.append(
                normalize_document(
                    source=source_label,
                    record_id=str(cluster.get("id") or cluster.get("title") or index),
                    title=cluster.get("title") or f"Last30Days result {index + 1}",
                    content=cluster.get("summary") or cluster.get("content") or "",
                    url=cluster.get("url") or cluster.get("source_url") or "",
                    timestamp=cluster.get("timestamp") or datetime.now(tz=UTC),
                    engagement=cluster.get("engagement_total") or cluster.get("engagement") or 0,
                    raw_metadata={"last30days_cluster": cluster},
                )
            )
        return documents


def _run_subprocess(command: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    workdir = data_dir()
    workdir.mkdir(parents=True, exist_ok=True)
    return subprocess.run(
        command,
        cwd=str(workdir),
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _parse_json_output(text: str) -> dict[str, Any]:
    candidate = text.strip()
    if not candidate:
        raise Last30DaysError("Last30Days returned no JSON output")
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start < 0 or end <= start:
            raise Last30DaysError("Last30Days returned invalid JSON output") from None
        try:
            payload = json.loads(candidate[start : end + 1])
        except json.JSONDecodeError as exc:
            raise Last30DaysError(f"Last30Days returned invalid JSON output: {exc}") from exc
    if not isinstance(payload, dict):
        raise Last30DaysError("Last30Days JSON root must be an object")
    return payload
