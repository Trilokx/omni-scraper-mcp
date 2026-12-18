# Changelog

## Unreleased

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
  updated quickstart for Claude Code, Claude Desktop, Cursor and Codex.
- Concrete vendor strategy: pinned version/commit, update procedure, `tools/vendor_status.py`.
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
