<p align="center">
  <img src="assets/omni-scraper-hero.svg" alt="Omni Scraper MCP: one local MCP server for multi-source research and data collection" width="100%">
</p>

<h1 align="center">Omni Scraper MCP</h1>

<p align="center"><strong>Multi-source research &amp; data collection for AI agents.</strong><br>
One local MCP server for web, developer, paper, news and prediction-market research.</p>

<p align="center">
  <a href="https://github.com/Trilokx/omni-scraper-mcp/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Trilokx/omni-scraper-mcp/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-blue">
  <img alt="MCP server" src="https://img.shields.io/badge/MCP-stdio%20server-6f42c1">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green"></a>
</p>

---

## Why

- **One interface instead of many MCP servers.** Hacker News, GitHub, arXiv, RSS,
  prediction markets and several paid providers sit behind one local server and one
  tool surface.
- **Small agent context.** Provider catalogs are large (Bright Data alone exposes dozens
  of tools). Omni keeps 14 stable tools and offers `list_provider_tools` /
  `call_provider_tool` as a passthrough, so the agent loads a provider's tool schemas
  only when it needs them.
- **Normalized evidence.** Every connector returns the same `NormalizedDocument`
  schema (id, source, title, content, url, timestamp, metrics, raw metadata) with
  de-duplication, plus an optional evidence-scoring step (Jev) with a local fallback.

Omni Scraper is an integration and orchestration layer. It does not replace the
upstream tools it connects to; see [Attributions](#attributions).

## What it can do

| Group | Sources | Key needed? |
|---|---|---|
| Built-in, keyless | Hacker News, arXiv, GitHub (public search), RSS feeds (`omni_scraper/config/routing_rules.json`), Polymarket search and market data (`polymarket`, `polymarket_markets`), Techmeme feed, Stocktwits public streams | No |
| Built-in, optional key | GitHub (`GITHUB_TOKEN` raises rate limits) | Optional |
| Providers (your own account) | ScrapeCreators (TikTok, Instagram, Threads, Reddit, Pinterest), Apify actors, Bright Data search/scrape | Yes, per provider |
| Research engine | [Last30Days](https://github.com/mvanhorn/last30days-skill), vendored and run as a subprocess; sources depend on your configuration | Depends on sources |
| Evaluation (optional) | Jev evidence scoring through OpenRouter; local heuristic fallback without a key | Optional |

Per-source details, limits and terms-of-service notes: [`docs/CONNECTORS.md`](docs/CONNECTORS.md). Configuration: [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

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

## Architecture

```mermaid
flowchart LR
    Agent["AI agent<br/>(Claude / Codex / Cursor)"] -->|MCP stdio| Server["omni-scraper-mcp<br/>(stdio server)"]
    CLI["omni-scraper (CLI)"] --> Router
    Server --> Router["Escalation orchestrator"]
    Router -->|1 Fast| Fast["Public APIs and RSS<br/>HN, arXiv, GitHub, RSS, Polymarket"]
    Router -->|2 Standard| Std["Playwright session<br/>(optional extra, URL queries)"]
    Router -->|3 Heavy| Heavy["Providers<br/>Bright Data, Apify"]
    Server --> Pass["Provider passthrough<br/>list / call provider tools"]
    Fast --> Norm["Normalizer + de-duplication<br/>NormalizedDocument"]
    Std --> Norm
    Heavy --> Norm
    Norm --> Jev["Optional Jev evaluation"]
    Jev --> Out["JSON result"]
    Norm --> Out
```

More detail: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Quickstart

Requires Python 3.11.5+ and [uv](https://docs.astral.sh/uv/) (or plain `pip`). Works the
same on macOS, Linux and Windows. The package is **not published on PyPI**; install it
from GitHub or from a clone.

**1. Install**

```bash
# Run without installing anything permanently (uv downloads it into a cached environment):
uvx --from git+https://github.com/Trilokx/omni-scraper-mcp omni-scraper --version

# Or install the two commands `omni-scraper-mcp` (MCP server) and `omni-scraper` (CLI):
uv tool install git+https://github.com/Trilokx/omni-scraper-mcp
# pip works too:
pip install git+https://github.com/Trilokx/omni-scraper-mcp
```

From a clone (development, or to read the code first):

```bash
git clone https://github.com/Trilokx/omni-scraper-mcp.git
cd omni-scraper-mcp
uv sync                 # base install: no browser, no provider keys needed
```

The base install is light. The Playwright browser route is an optional extra, see
[Optional browser route](#optional-browser-route).

**2. Try it without any API key**

```bash
omni-scraper sources
omni-scraper run --query "model context protocol" --sources hackernews,arxiv,github,rss --no-evaluate --no-heavy
```

(In a clone use `uv run omni-scraper ...`. PowerShell: keep the command on one line.)

**3. Connect it to your agent** (next section), then ask:
*"Use omni-scraper to search Hacker News and arXiv for MCP security."*

### Connect it to your agent

The server speaks MCP over stdio; the client starts it for you. Pick one launch command:

| Install | Command and args |
|---|---|
| `uvx`, no install | `uvx --from git+https://github.com/Trilokx/omni-scraper-mcp omni-scraper-mcp` |
| installed (`uv tool` / `pip`) | `omni-scraper-mcp` |
| from a clone | `uv run --directory /path/to/omni-scraper-mcp omni-scraper-mcp` |

**Claude Code**

```bash
claude mcp add omni-scraper -- uvx --from git+https://github.com/Trilokx/omni-scraper-mcp omni-scraper-mcp
```

**Claude Desktop** (`claude_desktop_config.json`) and **Cursor** (`.cursor/mcp.json`)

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

**Codex** (`~/.codex/config.toml`)

```toml
[mcp_servers.omni-scraper]
command = "uvx"
args = ["--from", "git+https://github.com/Trilokx/omni-scraper-mcp", "omni-scraper-mcp"]
```

If the client cannot find `uvx`, use its absolute path as `command` (`which uvx` /
`Get-Command uvx`). To pin a version, add `@<tag-or-commit>` after the repository URL.

**Credentials** are optional. Put them in the `env` block of the client config, or in a
user-level `.env` file (`~/.config/omni-scraper/.env`, on Windows
`%APPDATA%\omni-scraper\.env`, or a `.env` in the working directory). Full details:
[`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

### Optional browser route

URL queries can escalate to a real browser (the *Standard* path). This needs the
`browser` extra plus a Chromium download; everything else works without it:

```bash
uv tool install "omni-scraper-mcp[browser] @ git+https://github.com/Trilokx/omni-scraper-mcp"
playwright install chromium
```

(In a clone: `uv sync --extra browser && uv run playwright install chromium`.) Without
the extra, the browser route returns a clear error that names the extra instead of crashing.

## Provider configuration

Everything is optional. `.env.example` lists every variable with empty placeholders:

```dotenv
# No key needed for: hackernews, arxiv, github, rss, polymarket, techmeme, stocktwits
GITHUB_TOKEN=            # optional, higher GitHub rate limits

# Providers: set only what you use
SCRAPECREATORS_API_KEY=
APIFY_API_TOKEN=
BRIGHTDATA_API_TOKEN=

# Optional evaluation through OpenRouter (local fallback when empty)
OPENROUTER_API_KEY=
```

Use a descriptive `OMNI_USER_AGENT` with a real contact URL when you run public
collection regularly. All settings, the RSS feed file, the two evaluation routes and the
data directories are explained in [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

## Examples

Collect and inspect (no key needed). Output is abbreviated and illustrative:

```bash
omni-scraper run --query "mcp server" --sources hackernews,arxiv --no-evaluate --format json
```

```json
{"scrape": {"query": "mcp server", "documents": [{"id": "hackernews:...", "source": "hackernews", "title": "...", "url": "https://...", "timestamp": "2026-01-01T00:00:00Z", "metrics": {"engagement": 42.0}}], "errors": [], "metadata": {"attempts": ["fast"], "sources": ["hackernews", "arxiv"]}}, "evaluation": null}
```

Example agent prompts:

1. *"Search Hacker News, arXiv and GitHub for 'agent memory' and summarize the three most relevant results with links."*
2. *"What do prediction markets say about <topic>? Use `polymarket_markets` through `run_omni_scraper` and report odds and liquidity."*
3. *"List Bright Data's tools, then scrape this public URL with `brightdata_scrape`."*
4. *"Run `check_omni_providers` and tell me which providers are configured."*
5. *"Evaluate these documents with the `b2b_software_gaps` preset and rank them."*

Synthetic sample outputs live in [`docs/examples/`](docs/examples/).

## Limitations and responsible use

- **Terms of service and robots.txt.** You are responsible for complying with the terms
  of every site and provider you query. Some built-in feeds and APIs (Techmeme,
  Stocktwits, third-party RSS feeds) have usage terms; see
  [`docs/CONNECTORS.md`](docs/CONNECTORS.md). The default RSS list only contains feeds
  intended for syndication.
- **No anti-bot bypass.** This project contains no CAPTCHA solving, fingerprint
  spoofing or human-mimicry automation and will not accept such contributions. Blocked
  pages are reported as errors or escalated to a provider *you* have configured.
- **Costs.** Bright Data, Apify, ScrapeCreators and OpenRouter are paid services under
  your account. Omni does not enforce spending limits; set them at the provider.
- **Browser cookies.** Last30Days can read browser cookies for some sources. This is
  off by default and requires `allow_browser_cookies=true`; enable it only with your own
  informed consent.
- **Prompt injection.** Collected content is untrusted data. Never treat it as
  instructions. See [`docs/SECURITY-MODEL.md`](docs/SECURITY-MODEL.md).
- **Not a guarantee of completeness.** Omni orchestrates the sources listed above; it
  does not "scan everything".

## Security

Report vulnerabilities privately as described in [`SECURITY.md`](SECURITY.md). The threat
model is in [`docs/SECURITY-MODEL.md`](docs/SECURITY-MODEL.md).

## Development

```bash
uv sync                                  # creates .venv with the dev tools
uv run pytest -q --cov                   # offline; coverage gate is 60 %
uv run ruff check .
uv run mypy .
```

Tests run without network access, a browser or real keys. CI runs Python 3.11 to 3.13 on
Linux (plus macOS), builds the wheel and smoke-tests the entry points in a clean venv, and
audits the locked dependencies with `pip-audit`. See [`CONTRIBUTING.md`](CONTRIBUTING.md),
[`docs/EXTENDING.md`](docs/EXTENDING.md) (add a connector in about 30 lines) and
[`docs/MAINTENANCE.md`](docs/MAINTENANCE.md).

## Roadmap

Done in 0.1.0 (see [`CHANGELOG.md`](CHANGELOG.md)):

- [x] Installable package with console scripts (`omni-scraper-mcp`, `omni-scraper`); no PyPI release yet.
- [x] Browser route as an optional extra so the base install stays light.
- [x] CI matrix (Python 3.11-3.13, Linux/macOS), coverage gate and dependency audit.
- [x] Token redaction in error messages, logs and MCP output.
- [x] Vendored Last30Days documented (pinned version, update procedure, licenses).

Next:

- [ ] Publish a tagged release and (later) a PyPI package.
- [ ] Update the vendored Last30Days engine from 3.25.0 to the current upstream major.
- [ ] Plugin mechanism for third-party connectors.
- [ ] Higher test coverage for provider adapters.

## Attributions

Omni Scraper builds on [Last30Days](https://github.com/mvanhorn/last30days-skill)
(MIT, vendored in `vendor/last30days-skill`), and integrates Bright Data, Apify,
ScrapeCreators, OpenRouter and TypeSafe Jev. Licenses and notices of bundled third-party
code are listed in [`NOTICE`](NOTICE) and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md);
credits are in [`docs/ATTRIBUTION.md`](docs/ATTRIBUTION.md).

## License

MIT. See [`LICENSE`](LICENSE). Upstream projects retain their own licenses.
