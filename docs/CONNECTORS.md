# Connectors

Source name = the value accepted by `--sources` and by `run_omni_scraper`. `uv run python cli.py sources` lists them.

| Source | What it reads | Key | Limits and notes |
|---|---|---|---|
| `hackernews` | Hacker News search (Algolia API) | none | Public API; be considerate with request volume. |
| `github` | GitHub repository/issue search | optional `GITHUB_TOKEN` | Unauthenticated requests have low rate limits. Use a fine-grained token with no write scopes. |
| `arxiv` | arXiv API | none | Follow arXiv's API usage guidelines (low request rate). |
| `rss` | Feeds listed in `config/routing_rules.json` | none | Default feeds are syndication feeds. Add your own feeds there. Check each site's terms before adding feeds (Reddit and job-board feeds in particular restrict automated use). |
| `polymarket` | Market search (Last30Days-style text search) | none | Public data. |
| `polymarket_markets` | Gamma API market data: odds, volume, liquidity, spread | none | Public data. |
| `techmeme` | Techmeme public feed | none | Third-party editorial content; respect Techmeme's terms and use for personal research, with attribution and links. |
| `stocktwits` | Public symbol stream (ticker queries only) | none | Terms restrict some automated use; low volume only. May be blocked. |
| `scrape_creators` | TikTok, Instagram, Threads, Reddit, Pinterest via ScrapeCreators | `SCRAPECREATORS_API_KEY` | Paid credits. Query format `platform:query`. |
| `apify` | Apify actor datasets | `APIFY_API_TOKEN` | Paid usage. Default actor is configurable via `APIFY_ACTOR`; it is only an example, not a recommendation. |
| `brightdata` | Search/scrape through Bright Data MCP or Web Unlocker | `BRIGHTDATA_API_TOKEN` (or username/password for the proxy) | Paid usage. Used by the Heavy path. The hosted MCP URL contains your token; never paste it into logs or issues. |
| `last30days` | Vendored Last30Days research engine | depends on its sources | Many of its sources need their own keys. Browser-cookie access is off by default. |

## Responsible use

- You must comply with the terms of service and `robots.txt` of the sites and providers you access.
- Omni does not bypass access controls. A blocked source is reported as an error, or escalated to a provider you configured.
- Provider output is untrusted data (see [SECURITY-MODEL.md](SECURITY-MODEL.md)).
- Costs are billed by the providers on your account; set spending limits there.

## Not included

Trading, brokerage and account integrations are not part of this project.
