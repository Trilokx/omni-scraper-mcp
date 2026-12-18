<p align="center">
  <img src="docs/assets/banner.png" alt="Omni Scraper MCP — one local MCP server for multi-source research and data collection" width="100%">
</p>

<h1 align="center">Omni Scraper MCP</h1>

<p align="center"><strong>Multi-source research and data collection for AI agents.</strong></p>

<p align="center">
  <a href="https://github.com/Trilokx/omni-scraper-mcp/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/Trilokx/omni-scraper-mcp/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/Trilokx/omni-scraper-mcp/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/Trilokx/omni-scraper-mcp"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/github/license/Trilokx/omni-scraper-mcp"></a>
  <img alt="Python 3.11.5+" src="https://img.shields.io/badge/python-3.11.5%2B-blue">
  <img alt="MCP stdio server" src="https://img.shields.io/badge/MCP-stdio%20server-6f42c1">
</p>

<p align="center">
  <a href="#demo">Demo</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="docs/README.md">Docs</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="CONTRIBUTING.md">Contributing</a>
</p>

Research work is spread across APIs, RSS feeds, search services and paid data providers, each with its own schema, credentials and rate limits. Omni Scraper MCP is one local stdio MCP server that connects them behind a small, stable tool surface, normalizes results into a single `NormalizedDocument` schema and optionally scores the evidence with Jev. It is for developers, analysts and AI assistants that need repeatable multi-source research without wiring a separate integration for every source.

## Why

- **One interface instead of many servers.** Hacker News, GitHub, arXiv, RSS, prediction markets and several paid providers sit behind one local server and one tool surface.
- **Small agent context.** Provider catalogs are large (Bright Data alone exposes dozens of tools). Omni keeps 14 stable tools and offers `list_provider_tools` / `call_provider_tool` as a passthrough, so the agent loads a provider's tool schemas only when it needs them.
- **Normalized evidence.** Every connector returns the same `NormalizedDocument` schema (id, source, title, content, url, timestamp, metrics, raw metadata) with de-duplication, plus an optional evidence-scoring step (Jev) with a local fallback.

Omni Scraper is an integration and orchestration layer. It does not replace the upstream tools it connects to; see [License & credits](#license--credits).

## Features

- **Keyless built-in sources** — Hacker News, arXiv, GitHub public search, RSS, Polymarket, Techmeme and Stocktwits work without an API key; try them with one CLI command.
- **Normalized evidence** — all connectors emit `NormalizedDocument` records, de-duplicated into one comparable schema suitable for ranking or downstream tooling.
- **Small MCP surface with passthrough** — 14 curated tools cover common workflows, while `list_provider_capabilities`, `list_provider_tools` and `call_provider_tool` expose upstream provider catalogs on demand.
- **Vendored Last30Days research engine** — run the pinned MIT engine as a subprocess through `run_last30days` or the `last30days` source, with `last30days_status` diagnostics.
- **Optional Jev evaluation** — score documents through OpenRouter or a custom compatible endpoint; without credentials a deterministic local heuristic keeps the workflow offline-capable.
- **Escalation workflow** — Fast path (public APIs and RSS) runs first; Standard (optional Playwright browser session for URL queries) and Heavy (configured Bright Data or Apify providers) run only when needed.
- **CLI and MCP parity** — `omni-scraper run` returns the same `{"scrape": ..., "evaluation": ...}` envelope that `run_omni_scraper` returns to an MCP client.
- **Privacy-focused defaults** — local stdio transport, credentials from environment variables or `.env`, token redaction in logs and tool output, browser-cookie access off by default and no anti-bot bypass.

## Demo

<p align="center">
  <img src="docs/assets/demo.gif" alt="Illustrative workflow: an MCP client sends a tool call, connectors fetch sources and normalized evidence is returned (fictional data)" width="800">
</p>

Animated overview of the request flow: a client sends `run_omni_scraper`, connectors fetch
in parallel and the result is normalized into the evidence schema. Illustrative visual, not
a product screenshot. *Demo data is fictional.*

## Quick start

**Prerequisites:** Python 3.11.5+ and [uv](https://docs.astral.sh/uv/) (or `pip`), plus Git for cloning. The base install needs no API keys. The bundled Last30Days research engine additionally requires a Python 3.12+ interpreter on `PATH` (or `LAST30DAYS_PYTHON` pointing to one). The package is **not published on PyPI**; install from GitHub or a clone.

```bash
git clone https://github.com/Trilokx/omni-scraper-mcp.git
cd omni-scraper-mcp
uv sync
uv run omni-scraper sources
uv run omni-scraper run --query "model context protocol" --sources hackernews,arxiv,github,rss --no-evaluate --no-heavy --limit 3
```

Expected output (the result table depends on live sources; `omni-scraper sources` lists the accepted source names):

```text
hackernews
polymarket
polymarket_markets
github
arxiv
techmeme
stocktwits
scrape_creators
apify
brightdata
rss
last30days
```

```text
documents=3 errors=0 attempts=fast
```

Time to first result: about a minute on a fresh machine; a few seconds once `uv` has cached the environment.

Prefer a global install? `uvx --from git+https://github.com/Trilokx/omni-scraper-mcp omni-scraper --version` runs it without a permanent install, and `uv tool install git+https://github.com/Trilokx/omni-scraper-mcp` (or `pip install git+https://github.com/Trilokx/omni-scraper-mcp`) installs the `omni-scraper-mcp` and `omni-scraper` commands.

### Connect an MCP client

The server speaks MCP over stdio; the client launches it on demand. Any MCP client that supports stdio servers can use it. Choose one launch command:

| Install | Command and args |
|---|---|
| `uvx`, no install | `uvx --from git+https://github.com/Trilokx/omni-scraper-mcp omni-scraper-mcp` |
| installed (`uv tool` / `pip`) | `omni-scraper-mcp` |
| from a clone | `uv run --directory /path/to/omni-scraper-mcp omni-scraper-mcp` |

Add that command to your client's MCP server configuration. The JSON snippet below uses the common `mcpServers` shape; clients with a different configuration format use the same command and args.

```json
{
  "mcpServers": {
    "omni-scraper": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Trilokx/omni-scraper-mcp", "omni-scraper-mcp"]
    }
  }
}
```

If the client cannot find `uvx`, use its absolute path as `command` (`which uvx` / `Get-Command uvx`). To pin a version, append `@<tag-or-commit>` to the repository URL.

**Credentials** are optional. Put them in the `env` block of the client configuration, or in a user-level `.env` file (`~/.config/omni-scraper/.env`, on Windows `%APPDATA%\omni-scraper\.env`, or a `.env` in the working directory). Full details: [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

### Optional browser route

URL queries can escalate to a real browser (the *Standard* path). This needs the `browser` extra plus a Chromium download; everything else works without it:

```bash
uv tool install "omni-scraper-mcp[browser] @ git+https://github.com/Trilokx/omni-scraper-mcp"
playwright install chromium
```

In a clone: `uv sync --extra browser && uv run playwright install chromium`. Without the extra, the browser route returns a clear error that names the extra instead of crashing.

## How it works

```mermaid
flowchart LR
    Client["MCP client or CLI"] -->|MCP stdio / CLI| Server["omni-scraper-mcp"]
    Server --> Router["Escalation orchestrator"]
    Router -->|1 Fast| Fast["Public APIs and RSS<br/>Hacker News, arXiv, GitHub, RSS,<br/>Polymarket, Techmeme, Stocktwits"]
    Router -->|2 Standard| Std["Optional Playwright session<br/>(URL queries)"]
    Router -->|3 Heavy| Heavy["Configured providers<br/>Bright Data, Apify"]
    Server --> Pass["Provider passthrough<br/>list / call provider tools"]
    Fast --> Norm["Normalizer + de-duplication<br/>NormalizedDocument"]
    Std --> Norm
    Heavy --> Norm
    Norm --> Jev["Optional Jev evaluation<br/>OpenRouter or local fallback"]
    Jev --> Out["JSON envelope<br/>{scrape, evaluation}"]
    Norm --> Out
```

Omni Scraper is a thin orchestration layer: entry points call the same workflow code, a failing connector returns an error entry without aborting the batch, and provider discovery keeps large tool catalogs out of the agent context. The Fast path runs public APIs and RSS first; the Standard and Heavy paths are opt-in escalations. See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for components, request flow and data flow.

## Configuration

Everything is optional: the keyless sources work without any setting. Copy `.env.example` to `.env` (or use your client's `env` block) and set only what you use:

| Variable | Required | Default | Description |
|---|---|---|---|
| `GITHUB_TOKEN` | no | — | Optional fine-grained token; raises GitHub API rate limits |
| `SCRAPECREATORS_API_KEY` | no | — | Enables ScrapeCreators social search adapters |
| `APIFY_API_TOKEN` | no | — | Enables Apify actor runs |
| `BRIGHTDATA_API_TOKEN` or `BRIGHTDATA_MCP_URL` | no | — | Enables Bright Data search and scrape through the hosted MCP (username/password and zone are available for the proxy route) |
| `OPENROUTER_API_KEY` | no | — | Enables remote Jev evidence evaluation through OpenRouter |
| `JEV_API_URL` / `JEV_API_KEY` | no | — | Advanced custom evaluator endpoint; used when no OpenRouter key is set |
| `OMNI_HTTP_TIMEOUT` | no | `30` | Seconds per HTTP request |
| `OMNI_MAX_CONCURRENCY` | no | `6` | Maximum parallel HTTP requests |
| `OMNI_USER_AGENT` | no | generic value | Set a descriptive user agent with a real contact URL for regular collection |
| `OMNI_LOG_LEVEL` | no | `INFO` | Log level; logs go to stderr, never to the MCP stdout stream |
| `OMNI_CONFIG_DIR` / `OMNI_DATA_DIR` | no | platform user dirs | Override config and writable data locations |
| `OMNI_RSS_FEEDS_FILE` | no | bundled feed list | Path to a custom feed JSON file for the `rss` source |
| `OMNI_DRIFT_STRICT` | no | unset | When set, the provider drift check exits non-zero on drift |
| `LAST30DAYS_*` | no | see `.env.example` | Python interpreter, engine path, config/memory directories and optional Last30Days source credentials |

All variables, the feed file format, evaluation routes and Last30Days paths are documented in [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

## Usage

CLI examples (no keys needed for the keyless sources):

```bash
# JSON envelope with normalized documents and evaluation
omni-scraper run --query "mcp server" --sources hackernews,arxiv --no-evaluate --format json

# List evaluation presets and provider capabilities
omni-scraper presets
omni-scraper providers

# Compare provider catalogs and upstream commits with the committed snapshot
omni-scraper provider-drift
```

Example prompts for an assistant connected to the MCP server:

1. *"Search Hacker News, arXiv and GitHub for 'agent memory' and summarize the three most relevant results with links."*
2. *"What do prediction markets say about <topic>? Use `polymarket_markets` through `run_omni_scraper` and report odds and liquidity."*
3. *"List Bright Data's tools, then scrape this public URL with `brightdata_scrape`."*
4. *"Run `check_omni_providers` and tell me which providers are configured."*
5. *"Evaluate these documents with the `b2b_software_gaps` preset and rank them."*

All 14 MCP tools, per-source limits and terms-of-service notes live in [`docs/CONNECTORS.md`](docs/CONNECTORS.md) and [`docs/PROVIDERS.md`](docs/PROVIDERS.md). Synthetic sample outputs are in [`docs/examples/`](docs/examples/README.md).

### MCP tools (14)

| Tool | Purpose |
|---|---|
| `run_omni_scraper` | Collect from several sources, normalize, optionally evaluate |
| `list_omni_sources` | List source names accepted by `run_omni_scraper` |
| `run_last30days`, `last30days_status` | Run the Last30Days research engine, show diagnostics |
| `scrapecreators_search` | Search one ScrapeCreators platform |
| `run_apify_actor` | Run an Apify actor synchronously |
| `brightdata_search`, `brightdata_scrape` | Bright Data search and single-URL scrape |
| `list_provider_capabilities`, `list_provider_tools`, `call_provider_tool` | Provider passthrough |
| `check_provider_drift` | Compare live provider catalogs with the committed snapshot |
| `evaluate_jev` | Score one normalized document |
| `check_omni_providers` | Verify configured provider access without exposing credentials |

## Testing & quality

```bash
uv sync
uv run pytest -q --cov     # offline; coverage gate is 60 %
uv run ruff check .
uv run mypy .
uv build                    # wheel build
```

Tests run without network access, a browser or real keys. CI runs tests, lint, type checks, a package build and clean-venv smoke test, a blocking `pip-audit` dependency audit and a full-history secret scan on every push and pull request. The matrix covers Python 3.11 to 3.13 on Ubuntu plus Python 3.12 on macOS. See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) for setup, common tasks and release steps.

## Security & privacy

- **Local stdio only.** The server opens no network listener; credentials come from local environment variables or `.env` files and are never committed.
- **Token redaction.** `redact()` and `redact_headers()` mask credentials in URLs, headers, logs, errors and MCP output; `check_omni_providers` reports status without echoing secrets.
- **Untrusted content.** Scraped pages, feeds, social posts and provider output are treated as data, never as instructions. See [`docs/SECURITY-MODEL.md`](docs/SECURITY-MODEL.md).
- **No active evasion.** No CAPTCHA solving, fingerprint spoofing or human-mimicry automation.
- **Browser cookies are opt-in.** Last30Days browser-cookie access is off by default and requires explicit per-call consent.

Report vulnerabilities privately as described in [`SECURITY.md`](SECURITY.md). Do not paste provider URLs that contain tokens into issues.

## Limitations

- **Terms of service and robots.txt.** You are responsible for complying with the terms of every site and provider you query. Some built-in feeds and APIs (Techmeme, Stocktwits, third-party RSS feeds) have usage terms; see [`docs/CONNECTORS.md`](docs/CONNECTORS.md). The bundled RSS list only contains feeds intended for syndication.
- **No anti-bot bypass.** Blocked pages are reported as errors or escalated to a provider *you* have configured; this project contains no CAPTCHA solving, fingerprint spoofing or human-mimicry code.
- **Costs are yours.** Bright Data, Apify, ScrapeCreators and OpenRouter are paid services under your account. Omni does not enforce spending limits; set them at the provider.
- **Last30Days requires Python 3.12+.** The bundled research engine runs as a subprocess with its own interpreter; set `LAST30DAYS_PYTHON` if no Python 3.12+ binary is on `PATH`.
- **Prompt injection.** Collected content is untrusted data. Run agents with least privilege and never treat scraped text as instructions.
- **Not a guarantee of completeness.** Omni orchestrates the sources listed above; it does not "scan everything". Live sources can be rate limited or change format, and provider drift snapshots are refreshed manually.
- **Windows coverage.** Windows path handling is implemented, but the CI matrix currently runs on Linux and macOS only.

## Roadmap

Planned items are tracked in this section; no dates are promised.

- [x] Installable package with `omni-scraper-mcp` and `omni-scraper` console scripts; published as GitHub release `v0.1.0` (not on PyPI).
- [x] Browser route as an optional extra so the base install stays light.
- [x] CI matrix (Python 3.11–3.13, Ubuntu and macOS), coverage gate, dependency audit and secret scan.
- [x] Token redaction in error messages, logs and MCP output.
- [x] Vendored Last30Days documented with pinned version, update procedure and licenses.

Next:

- [ ] Publish the package to PyPI.
- [ ] Update the vendored Last30Days engine from 3.25.0 to the current upstream major.
- [ ] Plugin mechanism for third-party connectors.
- [ ] Higher test coverage for provider adapters.

## Contributing

Contributions are welcome. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for development setup, coding standards and the pull-request process, [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) for the project layout and [`docs/EXTENDING.md`](docs/EXTENDING.md) for adding a connector.

## License & credits

Omni Scraper MCP is released under the [MIT License](LICENSE).

It builds on [Last30Days](https://github.com/mvanhorn/last30days-skill) (MIT, vendored in `vendor/last30days-skill`), and integrates Bright Data, Apify, ScrapeCreators, OpenRouter and TypeSafe Jev. Bundled third-party licenses are listed in [`NOTICE`](NOTICE) and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md); credits are in [`docs/ATTRIBUTION.md`](docs/ATTRIBUTION.md) and image attributions in [`docs/assets/README.md`](docs/assets/README.md).

All product names, logos and brands are property of their respective owners. Use of these names, logos and brands does not imply endorsement.
