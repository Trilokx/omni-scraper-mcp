# Configuration

Everything is optional: the keyless sources (Hacker News, arXiv, GitHub public search,
RSS, Polymarket, Techmeme, Stocktwits) work without any setting.

## Where settings come from

Highest priority first:

1. Environment variables, for example the `env` block of your MCP client config.
2. A `.env` file in the working directory.
3. A user-level `.env`: `~/.config/omni-scraper/.env` (macOS/Linux, honours `XDG_CONFIG_HOME`) or
   `%APPDATA%\omni-scraper\.env` (Windows). Override the directory with `OMNI_CONFIG_DIR`.

`.env.example` in the repository lists every variable with an empty placeholder. Secrets
never belong in the repository; `.env` is git-ignored. Example client config with a key:

```json
{
  "mcpServers": {
    "omni-scraper": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Trilokx/omni-scraper-mcp", "omni-scraper-mcp"],
      "env": { "GITHUB_TOKEN": "<your token>" }
    }
  }
}
```

The exact config file location and format depend on your MCP client; the launch command and
`env` entries above are the same for all stdio clients.

## Feeds (the one place)

The `rss` source reads **one** JSON file with an `rss_feeds` object (name to URL):

```json
{ "rss_feeds": { "hn_new": "https://hnrss.org/newest", "my_blog": "https://example.com/feed.xml" } }
```

Resolution order: `OMNI_RSS_FEEDS_FILE` (any path) → `routing_rules.json` in the user
config directory above → the bundled default `omni_scraper/config/routing_rules.json`.
To customise feeds without editing the installed package, copy the bundled file to the
user config directory and edit that copy. The bundled default only lists syndication
feeds (Hacker News front-page feed, arXiv cs.AI, GitHub blog). Check a site's terms before
adding feeds; see [CONNECTORS.md](CONNECTORS.md).

Other bundled config (read-only defaults, in `omni_scraper/config/`): `jev_presets.json`
(evaluation presets), `provider_registry.json` (provider endpoints, capabilities),
`provider_snapshots.json` (drift baseline).

## Evaluation routes ("Jev")

`run_omni_scraper` can score documents (`--no-evaluate` / `evaluate=false` skips it).
Exactly one route is used, checked in this order:

| Route | Enabled by | Notes |
|---|---|---|
| OpenRouter | `OPENROUTER_API_KEY` (optional `OPENROUTER_BASE_URL`, `OPENROUTER_JEV_MODEL`) | Calls the TypeSafe Jev Decisions endpoint through OpenRouter. |
| Custom endpoint | `JEV_API_URL` (+ optional `JEV_API_KEY`) | Advanced: your own compatible service. Only used when no OpenRouter key is set. |
| Local heuristic | nothing | Default. Recency/engagement/keyword scoring, no network. |

If a remote route fails, the evaluator falls back to the local heuristic. Most users need
only the first or the last row. A direct TypeSafe route is not implemented yet; `TYPESAFE_API_KEY`
is not read by the current code (the evaluator uses OpenRouter or `JEV_API_URL`).

## Providers

| Variable | Provider |
|---|---|
| `SCRAPECREATORS_API_KEY`, `SCRAPECREATORS_BASE_URL`, `SCRAPECREATORS_MCP_URL` | ScrapeCreators (social platforms) |
| `APIFY_API_TOKEN`, `APIFY_ACTOR`, `APIFY_MCP_URL` | Apify; the actor setting is an example, not a default recommendation |
| `BRIGHTDATA_API_TOKEN` / `BRIGHTDATA_MCP_URL`, or `BRIGHTDATA_USERNAME` + `BRIGHTDATA_PASSWORD` (+ `BRIGHTDATA_ZONE`) | Bright Data (hosted MCP or proxy) |

The Bright Data hosted MCP URL carries the token as `?token=`. Omni masks such values in
errors, logs and MCP output (see [SECURITY-MODEL.md](SECURITY-MODEL.md)), but do not paste
the URL into issues.

## Runtime, paths and maintenance

| Variable | Default | Meaning |
|---|---|---|
| `OMNI_HTTP_TIMEOUT` | `30` | Seconds per HTTP request |
| `OMNI_MAX_CONCURRENCY` | `6` | Parallel requests |
| `OMNI_USER_AGENT` | `OmniScraper/1.0 (+https://example.invalid/contact)` | Use a descriptive one with a real contact URL for regular collection |
| `OMNI_LOG_LEVEL` | `INFO` | Logs go to stderr, never to the MCP stdout stream |
| `OMNI_CONFIG_DIR` | platform config dir | Location of the user-level `.env` and optional feed/config overrides |
| `OMNI_DATA_DIR` | `./data` in a checkout, else `~/.local/share/omni-scraper` (Windows `%LOCALAPPDATA%\omni-scraper`) | Last30Days config and memory |
| `OMNI_RSS_FEEDS_FILE` | bundled feed file | Custom RSS feed JSON for the `rss` source |
| `OMNI_DRIFT_STRICT` | unset | When set, `provider-drift` / `check_provider_drift` exits non-zero on drift |
| `LAST30DAYS_*` | see `.env.example` | Python interpreter, engine path, config and memory directories, reasoning provider and optional source credentials |

The Last30Days engine is a separate process and requires Python 3.12+. Set
`LAST30DAYS_PYTHON` to its interpreter when no Python 3.12+ binary is on `PATH`; the adapter
otherwise looks for `python3.13`, `python3.12` and `python3`. `OPENROUTER_API_KEY`,
`SCRAPECREATORS_API_KEY`, `APIFY_API_TOKEN` and Bright Data credentials can also be used by
the engine when present.
