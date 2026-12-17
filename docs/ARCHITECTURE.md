# Architecture

Omni Scraper is a thin orchestration layer. Entry points call the same workflow code.

```mermaid
flowchart TB
    subgraph Entry["Entry points"]
        MCP["mcp_server.py (stdio MCP)"]
        CLI["cli.py"]
    end
    subgraph Workflows["workflows/"]
        ESC["EscalationOrchestrator"]
        FAST["FastPath"]
        STD["StandardPath (Playwright)"]
        HEAVY["HeavyPath (Bright Data / Apify)"]
    end
    subgraph Connectors["connectors/"]
        REG["registry.py"]
        PUB["Public sources<br/>HN, arXiv, GitHub, RSS,<br/>Polymarket, Techmeme, Stocktwits"]
        PROV["Provider adapters<br/>ScrapeCreators, Apify, Bright Data"]
        L30["Last30Days runner (subprocess)"]
    end
    subgraph Pipelines["pipelines/"]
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
| `mcp_server.py`, `cli.py` | Entry points. The MCP server exposes 14 tools over stdio. |
| `connectors/` | `BaseConnector` contract, shared `HttpClient` (retry, bounded concurrency), the registry that maps a source name to a connector. |
| `connectors/last30days_engine/` | Omni's own adapters for public sources and the subprocess runner for the vendored Last30Days engine (the name is historical). |
| `pipelines/` | `NormalizedDocument` schema and de-duplication, optional Jev evaluation, provider registry and passthrough gateway, drift checks. |
| `workflows/` | Escalation: **Fast** (public APIs/RSS) first; **Standard** (Playwright session, only for URL queries) and **Heavy** (configured providers) when fast results are empty or blocked. |
| `skills/` | Playwright session helper, network capture, resilient parser, rate limiter. |
| `config/` | `routing_rules.json` (RSS feed list), `jev_presets.json`, `provider_registry.json`, `provider_snapshots.json`. |
| `vendor/` | Vendored Last30Days (MIT), see `NOTICE`. |

## Request flow (`run_omni_scraper`)

1. The orchestrator builds one connector per requested source and queries them concurrently (Fast Path). A failing connector produces an error entry; it never aborts the batch.
2. If nothing was found, or an error looks retryable/blocked, and escalation is allowed, the Standard path (URL queries only) and the Heavy path (Bright Data/Apify, only if configured) run.
3. Results are normalized to `NormalizedDocument` and de-duplicated.
4. Optionally each document is scored by Jev (OpenRouter) with a local fallback when no key is set.
5. The tool returns one JSON envelope: `{"scrape": ..., "evaluation": ...}`.

## Provider passthrough

`list_provider_capabilities`, `list_provider_tools` and `call_provider_tool` talk to provider MCPs on demand, so provider catalogs are never loaded into the agent context up front. Endpoints are defined in `config/provider_registry.json`.
