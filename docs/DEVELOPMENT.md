# Development

## Requirements

- Python 3.11.5+
- [uv](https://docs.astral.sh/uv/) (or plain `pip` with the requirements files)
- Optional: a Python 3.12+ interpreter for the vendored Last30Days engine (set
  `LAST30DAYS_PYTHON` if it is not on `PATH`)

## Setup

```bash
git clone https://github.com/Trilokx/omni-scraper-mcp.git
cd omni-scraper-mcp
uv sync
cp .env.example .env   # optional: only needed for provider credentials
```

`uv sync` installs the base package plus dev tools. Add `--extra browser` if you work on
the optional Playwright route.

## Common tasks

| Task | Command |
|---|---|
| Run tests with coverage | `uv run pytest -q --cov` |
| Lint | `uv run ruff check .` |
| Type check | `uv run mypy .` |
| Build wheel and sdist | `uv build` |
| Run the CLI | `uv run omni-scraper --help` |
| Start the MCP server | `uv run omni-scraper-mcp` |
| Check provider drift | `uv run omni-scraper provider-drift` |
| Compare vendored engine | `python3 tools/vendor_status.py` |

Tests must pass without network access and without real API keys; mock HTTP with `httpx`
or a fake client. Do not write tests that depend on the current date or time: inject the
clock or use fixed data. See [`CONTRIBUTING.md`](../CONTRIBUTING.md) for the contribution
boundaries.

## Project layout

```text
omni_scraper/
├── mcp_server.py          stdio MCP server with 14 tools
├── cli.py                 Rich terminal output and JSON export
├── paths.py               config, data and vendored-engine locations
├── connectors/            BaseConnector, HttpClient, registry, provider adapters
│   └── public_sources/    HN, arXiv, GitHub, RSS, Polymarket, Techmeme, Stocktwits, Last30Days subprocess
├── pipelines/             normalization, Jev evaluation, provider registry/gateway, drift helpers
├── workflows/             Fast, Standard and Heavy paths plus escalation orchestrator
├── skills/                browser session, network capture, parser, rate limiter
├── scripts/               provider drift check and snapshot refresh
└── config/                routing rules, Jev presets, provider registry and snapshots
tests/                     offline pytest suite with mocked HTTP
docs/                      architecture, configuration, connectors, quickstart, security, maintenance, examples, assets
vendor/last30days-skill/   unmodified MIT Last30Days 3.25.0 runtime (bundled into the wheel)
tools/                     maintainer utilities such as vendor_status.py
.github/                   CI workflow, Dependabot config, issue and PR templates
```

## CI

The `.github/workflows/ci.yml` workflow runs on pushes to `main` and on pull requests. It
has four jobs:

- `test`: Python 3.11, 3.12 and 3.13 on Ubuntu plus Python 3.12 on macOS; pytest with the
  60% coverage gate, `ruff check .` and `mypy .`.
- `package`: `uv build`, then install the wheel into a clean venv and smoke-test both entry
  points while asserting Playwright is not part of the base install.
- `audit`: `pip-audit` over the locked runtime dependencies (blocking).
- `secret-scan`: gitleaks over the full history using `.gitleaks.toml`.

No repository secrets are required for the default CI path.

## Release process

1. Update `CHANGELOG.md` under a new version heading.
2. Bump the version in `pyproject.toml` and `omni_scraper/__init__.py`.
3. Open a pull request; merge when CI is green.
4. Tag `vX.Y.Z` on `main` and publish the GitHub release with notes from the changelog.
   PyPI publication is planned but not enabled yet.
