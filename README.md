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
| Built-in, keyless | Hacker News, arXiv, GitHub (public search), RSS feeds (`config/routing_rules.json`), Polymarket search and market data (`polymarket`, `polymarket_markets`), Techmeme feed, Stocktwits public streams | No |
| Built-in, optional key | GitHub (`GITHUB_TOKEN` raises rate limits) | Optional |
| Providers (your own account) | ScrapeCreators (TikTok, Instagram, Threads, Reddit, Pinterest), Apify actors, Bright Data search/scrape | Yes, per provider |
| Research engine | [Last30Days](https://github.com/mvanhorn/last30days-skill), vendored and run as a subprocess; sources depend on your configuration | Depends on sources |
| Evaluation (optional) | Jev evidence scoring through OpenRouter; local heuristic fallback without a key | Optional |

Per-source details, limits and terms-of-service notes: [`docs/CONNECTORS.md`](docs/CONNECTORS.md).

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
    Agent["AI agent<br/>(Claude / Codex / Cursor)"] -->|MCP stdio| Server["mcp_server.py"]
    CLI["cli.py"] --> Router
    Server --> Router["Escalation orchestrator"]
    Router -->|1 Fast| Fast["Public APIs and RSS<br/>HN, arXiv, GitHub, RSS, Polymarket"]
    Router -->|2 Standard| Std["Playwright session<br/>(optional, URL queries)"]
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

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/). Works the same on
macOS, Linux and Windows; use whichever shell you prefer.

**1. Clone and install**

```bash
git clone https://github.com/Trilokx/omni-scraper-mcp.git
cd omni-scraper-mcp
uv venv --python 3.11
uv pip install -r requirements.txt
```

On Windows PowerShell the same commands work (`cd omni-scraper-mcp` etc.).
The optional browser path additionally needs `uv run playwright install chromium`.

**2. Try it without any API key**

```bash
uv run python cli.py sources
uv run python cli.py run --query "model context protocol" \
  --sources hackernews,arxiv,github,rss --no-evaluate --no-heavy
```

PowerShell: use a backtick (`` ` ``) instead of `\` for line continuation, or put
the command on one line.

**3. Register the MCP server** (see the next section), then ask your agent:
*"Use omni-scraper to search Hacker News and arXiv for MCP security."*

Provider keys are optional: copy `.env.example` to `.env` and fill in only what you use
(`cp .env.example .env`, or `Copy-Item .env.example .env` on PowerShell).

### Connect it to your agent

The server speaks MCP over stdio. Use absolute paths to this checkout
(`/path/to/omni-scraper-mcp`; on Windows `C:\path\to\omni-scraper-mcp`).

**Claude Code**

```bash
claude mcp add omni-scraper -- uv run --directory /path/to/omni-scraper-mcp python mcp_server.py
```

**Claude Desktop / Cursor** (`claude_desktop_config.json`, `.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "omni-scraper": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/omni-scraper-mcp", "python", "mcp_server.py"]
    }
  }
}
```

**Codex**

```bash
codex mcp add omni-scraper -- uv run --directory /path/to/omni-scraper-mcp python mcp_server.py
```

Secrets stay in the repository-local `.env`, so they never appear in the client config.
A packaged `uvx omni-scraper-mcp` install is on the [roadmap](#roadmap).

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
collection regularly.

## Examples

Collect and inspect (no key needed). Output is abbreviated and illustrative:

```bash
uv run python cli.py run --query "mcp server" --sources hackernews,arxiv --no-evaluate --format json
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
uv venv --python 3.11
uv pip install -r requirements-dev.txt
uv run pytest -q
uv run ruff check .
uv run mypy .
```

Tests run without network access or real keys. See [`CONTRIBUTING.md`](CONTRIBUTING.md),
[`docs/EXTENDING.md`](docs/EXTENDING.md) (add a connector in about 30 lines) and
[`docs/MAINTENANCE.md`](docs/MAINTENANCE.md).

## Roadmap

- Installable package with a console script (`uvx omni-scraper-mcp`).
- Optional extras for the browser path so the base install stays light.
- CI matrix (Python 3.11-3.13, Linux/macOS), coverage and dependency auditing.
- Token redaction in error messages and logs.
- Decide how the vendored Last30Days engine is distributed.

## Attributions

Omni Scraper builds on [Last30Days](https://github.com/mvanhorn/last30days-skill)
(MIT, vendored in `vendor/last30days-skill`), and integrates Bright Data, Apify,
ScrapeCreators, OpenRouter and TypeSafe Jev. Licenses and notices of bundled third-party
code are listed in [`NOTICE`](NOTICE) and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md);
credits are in [`docs/ATTRIBUTION.md`](docs/ATTRIBUTION.md).

## License

MIT. See [`LICENSE`](LICENSE). Upstream projects retain their own licenses.
