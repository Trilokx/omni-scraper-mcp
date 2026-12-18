# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/) and [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Docs
- Reworked `README.md` to the showcase structure: hero and badges, one-line positioning,
  pitch, features, demo, quick start with expected output and time to first result,
  architecture diagram, configuration table, usage, testing and quality, security,
  limitations, roadmap, project layout, contributing and credits.
- Added `docs/README.md`, `docs/DEVELOPMENT.md` and `docs/assets/README.md`; expanded
  `docs/ARCHITECTURE.md` with a request-flow sequence diagram and trust boundaries;
  documented the Last30Days Python 3.12+ interpreter requirement and `OMNI_DRIFT_STRICT`.
- Replaced client-specific quickstart examples with generic stdio MCP client configuration.
- Removed AI-assistant names from public descriptions, docs and issue templates so the
  project copy is tool-neutral; added the trademark non-endorsement notice.
- Integrated the showcase asset set in `docs/assets/` (banner, social preview, project mark,
  workflow visual and animated overview) with an attribution log for sources, fonts and
  trademark notices.

### CI and quality
- Added a full-history gitleaks secret-scan job with a narrow `.gitleaks.toml` allowlist
  for the synthetic token fixture used by the redaction tests.

## [0.1.0] - 2026-12-18

### Security
- Dependency floors raised for open Dependabot alerts: `lxml>=6.2`, `pytest>=9.0.3` (with
  `pytest-asyncio>=1.3`), and `requires-python>=3.11.5` so the lock resolves only the patched
  `soupsieve` 4.x.

### Packaging and install
- Installable package `omni-scraper-mcp` (hatchling): console scripts `omni-scraper-mcp`
  (stdio MCP server) and `omni-scraper` (CLI). Works with `uvx --from git+...`, `uv tool
  install`, `pip install .` and from a clone. Not published on PyPI.
- Code moved into the `omni_scraper` package (`omni_scraper.connectors`, `.pipelines`,
  `.workflows`, `.skills`, `.scripts`, `.config`) so generic top-level names such as `skills`
  or `workflows` no longer land in site-packages. The vendored Last30Days tree is bundled
  into the wheel; paths resolve for both a checkout and an installed wheel
  (`omni_scraper/paths.py`). User-level `.env` and feed file locations added.
- `playwright` is now an optional extra (`omni-scraper-mcp[browser]`); the base install
  and all HTTP/RSS sources work without it. Using the browser route without the extra gives
  a clear error that names the extra.
- Rename `connectors/last30days_engine/` to `omni_scraper/connectors/public_sources/`
  (it holds Omni's own adapters; the vendored engine lives in `vendor/`).
- Raise `lxml` upper bound to <7 and refresh `uv.lock` (certifi, pyjwt, soupsieve) so
  `pip-audit` is clean.

### Security
- Central `redact()` / `redact_headers()` in `omni_scraper/connectors/http.py`: masks tokens
  in URLs, headers, logs, errors and MCP output (Bright Data `?token=`). HTTP status errors
  are now `HttpRequestError` without the raw httpx message.

### CI and quality
- CI: Python 3.11-3.13 on Ubuntu plus macOS, concurrency group, current action majors,
  coverage gate (60 %, measured 65 %), wheel build and clean-venv smoke test, blocking
  `pip-audit`. Dependabot covers `uv`, `pip` and `github-actions`.
- New offline tests: CLI, Fast/Standard/Heavy workflows and orchestrator, drift script with a
  fake gateway, redaction, free sources (Hacker News, arXiv, GitHub, Techmeme, Stocktwits),
  HTTP retry, rate limiter, network capture, paths and vendor tooling. No clock-dependent tests.

### Docs
- New `docs/CONFIGURATION.md` (settings, the single feed file, the evaluation routes);
  updated quickstart with generic stdio MCP client configuration.
- Concrete vendoring strategy: pinned version/commit, update procedure, `tools/vendor_status.py`.
- Terms-of-service review of built-in sources documented in `docs/CONNECTORS.md`.

### Earlier cleanup (P0)
- Repair `config/routing_rules.json` (was invalid JSON) and add config/RSS tests.
- Remove the domain-specific market-briefing pipeline, provider referral metadata and the
  scheduled provider-drift workflow from the public core; the drift check stays a manual tool.
- Provider drift check: providers without a readable catalog are reported as `skipped`, not as drift.
- Rename `skills/stealth_session.py` to `skills/browser_session.py` and
  `skills/dynamic_evasion.py` to `skills/rate_limiter.py`.
- Make `mypy` clean; rewrite README; add architecture, quickstart, connector, security-model and
  extending docs; add NOTICE, third-party notices, issue/PR templates and Dependabot configuration.

[Unreleased]: https://github.com/Trilokx/omni-scraper-mcp/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Trilokx/omni-scraper-mcp/releases/tag/v0.1.0
