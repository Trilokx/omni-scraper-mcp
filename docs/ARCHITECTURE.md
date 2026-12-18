# Architecture

Omni Scraper is a thin orchestration layer. The MCP server and the CLI call the same
workflow code; all connectors normalize into one schema.

```mermaid
flowchart TB
    subgraph Entry["Entry points"]
        MCP["omni-scraper-mcp (stdio MCP)"]
        CLI["omni-scraper (CLI)"]
    end
    subgraph Workflows["omni_scraper/workflows/"]
        ESC["EscalationOrchestrator"]
        FAST["FastPath"]
        STD["StandardPath (Playwright, optional)"]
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

## Request flow (`run_omni_scraper`)

```mermaid
sequenceDiagram
    participant Client as MCP client or assistant
    participant Server as omni_scraper.mcp_server
    participant Orch as EscalationOrchestrator
    participant Sources as Connectors and providers
    participant Eval as JevEvaluator
    Client->>Server: run_omni_scraper(query, sources, evaluate)
    Server->>Orch: run(query, limit)
    Orch->>Sources: Fast path (public APIs and RSS)
    opt no results, retryable error or URL query
        Orch->>Sources: Standard (Playwright) and/or Heavy (configured providers)
    end
    Sources-->>Orch: NormalizedDocument records and per-source errors
    Orch-->>Server: ScrapeResult (normalized, de-duplicated)
    opt evaluate=true
        Server->>Eval: evaluate_many(documents)
        Eval-->>Server: scores or local heuristic fallback
    end
    Server-->>Client: JSON envelope {scrape, evaluation}
```

1. The orchestrator builds one connector per requested source and queries them concurrently
   (Fast path). A failing connector produces an error entry; it never aborts the batch.
2. If nothing was found, an error looks retryable/blocked, or the query is an `http(s)` URL,
   and escalation is allowed, the Standard path (URL queries only, Playwright optional) and
   the Heavy path (Bright Data/Apify, only if configured) run.
3. Results are normalized to `NormalizedDocument` and de-duplicated, capped at `limit`.
4. Optionally each document is scored by Jev (OpenRouter or a custom endpoint) with a local
   deterministic fallback when no key is set.
5. The MCP tool or CLI returns one JSON envelope: `{"scrape": ..., "evaluation": ...}`.

## Layers

| Path | Role |
|---|---|
| `omni_scraper/mcp_server.py`, `omni_scraper/cli.py` | Entry points. The MCP server exposes 14 tools over stdio. |
| `omni_scraper/connectors/` | `BaseConnector` contract, shared `HttpClient` (retry, bounded concurrency, redaction), the registry that maps a source name to a connector. |
| `omni_scraper/connectors/public_sources/` | Omni's own adapters for public sources (Hacker News, arXiv, GitHub, Polymarket, Techmeme, Stocktwits, ScrapeCreators) and `runner.py`, the subprocess adapter for the vendored Last30Days engine in `vendor/`. |
| `omni_scraper/pipelines/` | `NormalizedDocument` schema and de-duplication, optional Jev evaluation, provider registry and passthrough gateway, drift checks. |
| `omni_scraper/workflows/` | Escalation: **Fast** (public APIs/RSS) first; **Standard** (Playwright session, only for URL queries) and **Heavy** (configured providers) when fast results are empty or blocked. |
| `omni_scraper/skills/` | Optional Playwright session helper, network capture, resilient parser, rate limiter. |
| `omni_scraper/paths.py` | Locates bundled config, the vendored engine and writable data/config directories for a checkout and for an installed wheel. |
| `omni_scraper/config/` | `routing_rules.json` (RSS feed list), `jev_presets.json`, `provider_registry.json`, `provider_snapshots.json`. |
| `vendor/` (repo root) | Vendored Last30Days (MIT), see `NOTICE`; shipped inside the wheel as `omni_scraper/vendor/`. |

## Provider passthrough

`list_provider_capabilities`, `list_provider_tools` and `call_provider_tool` talk to provider
MCPs or the built-in adapters on demand, so provider catalogs are never loaded into the
agent context up front. Endpoints are defined in
`omni_scraper/config/provider_registry.json`. Remote tools are only called with the
operator's configured credentials; output is redacted before it reaches MCP clients.

## Boundaries and trust

- Scraped pages, feeds, social posts and provider responses are untrusted data and are
  never treated as instructions.
- Credentials are read from environment variables or local `.env` files and are not stored
  in the repository; `redact()` covers HTTP errors, logs and MCP output.
- The server uses local stdio only: it opens no network listener.
- The Last30Days engine runs as a separate subprocess with a Python 3.12+ interpreter and
  writes only to its configured memory/data directories or a user data path.
- See [`SECURITY-MODEL.md`](SECURITY-MODEL.md) for the full control list and limitations.
