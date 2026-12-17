# Architecture

Omni Scraper is a thin orchestration layer. Entry points call the same workflow code.

```mermaid
flowchart TB
    subgraph Entry["Entry points"]
        MCP["omni-scraper-mcp (stdio MCP)"]
        CLI["omni-scraper (CLI)"]
    end
    subgraph Workflows["omni_scraper/workflows/"]
        ESC["EscalationOrchestrator"]
        FAST["FastPath"]
        STD["StandardPath (Playwright)"]
        HEAVY["HeavyPath (Bright Data / Apify)"]
    end
    subgraph Connectors["omni_scraper/connectors/"]
        REG["registry.py"]
        PUB["Public sources<br/>HN, arXiv, GitHub, RSS,<br/>Polymarket, Techmeme, Stocktwits"]
        PROV["Provider adapters<br/>ScrapeCreators, Apify, Bright Data"]
        L30["Last30Days runner (subprocess)"]
    end
    subgraph Pipelines["omni_scraper/pipelines/"]
        NORM["normalize.py"]
        JEV["jev_evaluator.py"]
        GW["provider_gateway.py / provider_registry.py"]
    end
    MCP --> ESC
    CLI --> ESC
    MCP --> GW
    ESC --> FAST --> REG
    ESC --> STD
    ESC --> HEAVY --> PROV
    REG --> PUB
    REG --> PROV
    REG --> L30
    PUB --> NORM
    PROV --> NORM
    STD --> NORM
    NORM --> JEV
```

## Layers

| Path | Role |
|---|---|
| `omni_scraper/mcp_server.py`, `omni_scraper/cli.py` | Entry points. The MCP server exposes 14 tools over stdio. |
| `connectors/` | `BaseConnector` contract, shared `HttpClient` (retry, bounded concurrency), the registry that maps a source name to a connector. |
| `connectors/public_sources/` | Omni's own adapters for public sources (Hacker News, arXiv, GitHub, Polymarket, Techmeme, Stocktwits, ScrapeCreators) and `runner.py`, the subprocess adapter for the vendored Last30Days engine in `vendor/`. |
| `pipelines/` | `NormalizedDocument` schema and de-duplication, optional Jev evaluation, provider registry and passthrough gateway, drift checks. |
| `workflows/` | Escalation: **Fast** (public APIs/RSS) first; **Standard** (Playwright session, only for URL queries) and **Heavy** (configured providers) when fast results are empty or blocked. |
| `skills/` | Optional Playwright session helper, network capture, resilient parser, rate limiter. |
| `paths.py` | Locates bundled config, the vendored engine and writable data/config directories for a checkout and for an installed wheel. |
| `config/` | `routing_rules.json` (RSS feed list), `jev_presets.json`, `provider_registry.json`, `provider_snapshots.json`. |
| `vendor/` (repo root) | Vendored Last30Days (MIT), see `NOTICE`; shipped inside the wheel as `omni_scraper/vendor/`. |

## Request flow (`run_omni_scraper`)

1. The orchestrator builds one connector per requested source and queries them concurrently (Fast Path). A failing connector produces an error entry; it never aborts the batch.
2. If nothing was found, or an error looks retryable/blocked, and escalation is allowed, the Standard path (URL queries only) and the Heavy path (Bright Data/Apify, only if configured) run.
3. Results are normalized to `NormalizedDocument` and de-duplicated.
4. Optionally each document is scored by Jev (OpenRouter) with a local fallback when no key is set.
5. The tool returns one JSON envelope: `{"scrape": ..., "evaluation": ...}`.

## Provider passthrough

`list_provider_capabilities`, `list_provider_tools` and `call_provider_tool` talk to provider MCPs on demand, so provider catalogs are never loaded into the agent context up front. Endpoints are defined in `omni_scraper/config/provider_registry.json`.
