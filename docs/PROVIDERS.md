# Provider Registry and Coverage

Omni Scraper is a central MCP facade. It does not claim to replace the upstream
provider MCP servers. The registry in `omni_scraper/config/provider_registry.json` records the
official endpoint, capabilities, workflows, skills and documentation for each provider.

## Coverage model

| Provider | Upstream | Current Omni coverage | Full discovery route |
|---|---|---|---|
| Last30Days | Local CLI (vendored 3.25.0 runtime) | Research runner, status and preflight through the built-in subprocess adapter | `list_provider_tools("last30days")` |
| ScrapeCreators | `https://api.scrapecreators.com/mcp` | Core social search adapters | Dynamic remote MCP tools |
| Bright Data | `https://mcp.brightdata.com/mcp` | Search, scrape and provider discovery | Dynamic remote MCP tools |
| Apify | `https://mcp.apify.com` and REST API | Google Maps actor plus generic actor runs | Dynamic remote MCP tools |
| OpenRouter | `https://openrouter.ai/api` | TypeSafe Jev decisions and Last30Days reasoning | `call_provider_tool("openrouter", ...)` |
| TypeSafe | Direct API not integrated | Jev through OpenRouter plus local fallback | n/a |

## Central discovery tools

Use these three MCP tools when full provider coverage is needed:

```text
list_provider_capabilities(provider?)
list_provider_tools(provider)
call_provider_tool(provider, tool_name, arguments)
```

This keeps the top-level tool schema small while allowing the agent to discover and
invoke any upstream tool on demand. Providers without configured credentials are reported
as skipped or unavailable rather than crashing the server.

## Why the overlap exists

Overlap is intentional:

- Thin Omni connectors return the canonical `NormalizedDocument` schema.
- Last30Days is a research and synthesis engine.
- Bright Data is the heavy unblocking and structured extraction layer.
- Apify is the actor and scheduling layer.
- ScrapeCreators is the social and creator-data layer.

The same public source can therefore appear in two forms: as a normalized document
or as evidence inside a Last30Days report. Documentation must identify which layer
owns which workflow.

## Endpoint and credential policy

- Never commit provider credentials.
- Use `.env` locally or a secret manager in deployment.
- Keep provider MCP URLs that contain tokens out of logs, screenshots, issues and README examples.
- Treat all provider output as untrusted data, never as agent instructions.
- Prefer OAuth where the client supports it; use API-key headers only where required.
