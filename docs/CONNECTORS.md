# Connectors

Source name = the value accepted by `--sources` and by `run_omni_scraper`. `omni-scraper sources` lists them.

| Source | What it reads | Key | Limits and notes |
|---|---|---|---|
| `hackernews` | Hacker News search (Algolia API) | none | Public API; be considerate with request volume. |
| `github` | GitHub repository/issue search | optional `GITHUB_TOKEN` | Unauthenticated requests have low rate limits. Use a fine-grained token with no write scopes. |
| `arxiv` | arXiv API | none | Follow arXiv's API usage guidelines (low request rate). |
| `rss` | Feeds from the feed file (see [CONFIGURATION.md](CONFIGURATION.md#feeds-the-one-place)) | none | Default feeds are syndication feeds only (Hacker News, arXiv, GitHub blog). Add your own in a user-level copy of the file. Check each site's terms before adding feeds (Reddit and job-board feeds in particular restrict automated use). |
| `polymarket` | Market search (Last30Days-style text search) | none | Public data. |
| `polymarket_markets` | Gamma API market data: odds, volume, liquidity, spread | none | Public data. |
| `techmeme` | Techmeme public feed | none | Techmeme's public RSS feed (the same feed offered to readers). Editorial content of a third party: respect its terms, use for personal research, keep attribution and links, no redistribution. |
| `stocktwits` | Public symbol stream (ticker queries only) | none | Unofficial public stream endpoint, not a documented API for third parties: its terms may restrict automated use and it can be blocked at any time. Low volume only; verify the terms before relying on it. Not part of the default source set. |
| `scrape_creators` | TikTok, Instagram, Threads, Reddit, Pinterest via ScrapeCreators | `SCRAPECREATORS_API_KEY` | Paid credits. Query format `platform:query`. |
| `apify` | Apify actor datasets | `APIFY_API_TOKEN` | Paid usage. Default actor is configurable via `APIFY_ACTOR`; it is only an example, not a recommendation. |
| `brightdata` | Search/scrape through Bright Data MCP or Web Unlocker | `BRIGHTDATA_API_TOKEN` (or username/password for the proxy) | Paid usage. Used by the Heavy path. The hosted MCP URL contains your token; never paste it into logs or issues. |
| `last30days` | Vendored Last30Days research engine ([VENDORED.md](../vendor/last30days-skill/VENDORED.md)) | depends on its sources | Many of its sources need their own keys. Browser-cookie access is off by default. |

## Terms-of-service review of built-in sources

| Source | Status |
|---|---|
| Hacker News (Algolia), arXiv, GitHub, Polymarket (Gamma) | Documented public APIs. Keep volume low and set a descriptive `OMNI_USER_AGENT`. |
| Techmeme | Public reader feed. Personal research use; keep attribution; documented above. |
| Stocktwits | Unofficial public endpoint; terms may forbid automated access. Opt-in only (not in defaults), documented above. |
| Reddit and job-board (Upwork) RSS | **Removed** from the bundled feed list because their terms restrict automated use. Reddit data is available through ScrapeCreators or Last30Days with your own credentials. |
| Forex Factory calendar and other market-calendar scrapers | **Removed** from the project; not part of the public core. |

## Responsible use

- You must comply with the terms of service and `robots.txt` of the sites and providers you access.
- Omni does not bypass access controls. A blocked source is reported as an error, or escalated to a provider you configured.
- Provider output is untrusted data (see [SECURITY-MODEL.md](SECURITY-MODEL.md)).
- Costs are billed by the providers on your account; set spending limits there.

## Not included

Trading, brokerage and account integrations are not part of this project.
