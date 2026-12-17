# Quickstart

Requirements: Python 3.11.5+ and [uv](https://docs.astral.sh/uv/) (plain `pip` works too).
macOS, Linux and Windows are supported; commands are the same unless noted. The package is
**not on PyPI**: install it from GitHub or a clone.

## 1. Install

```bash
# no permanent install; uv caches an environment:
uvx --from git+https://github.com/Trilokx/omni-scraper-mcp omni-scraper --version

# permanent install of `omni-scraper-mcp` and `omni-scraper`:
uv tool install git+https://github.com/Trilokx/omni-scraper-mcp
# or: pip install git+https://github.com/Trilokx/omni-scraper-mcp
```

From a clone:

```bash
git clone https://github.com/Trilokx/omni-scraper-mcp.git
cd omni-scraper-mcp
uv sync
```

## 2. Try it without keys

```bash
omni-scraper sources
omni-scraper run --query "model context protocol" --sources hackernews,arxiv,github,rss --no-evaluate --no-heavy
```

In a clone prefix with `uv run`. PowerShell: write the command on one line (or use a backtick
for continuation). Hacker News, arXiv, GitHub (public search), RSS, Polymarket, Techmeme
and Stocktwits need no key. Without `OPENROUTER_API_KEY` evaluation uses a local heuristic.

## 3. Configure (optional)

Credentials go into the `env` block of your MCP client, or a `.env` file. See
[CONFIGURATION.md](CONFIGURATION.md) for locations, the feed file and the evaluation routes.

```bash
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
```

## 4. Connect an MCP client

Launch command: `uvx --from git+https://github.com/Trilokx/omni-scraper-mcp omni-scraper-mcp`
(or `omni-scraper-mcp` when installed, or `uv run --directory /path/to/omni-scraper-mcp omni-scraper-mcp` from a clone).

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

If the client cannot find `uvx`, use its absolute path as `command`. In JSON on Windows
escape backslashes (`C:\\path\\to\\uvx.exe`).

## 5. Verify

`omni-scraper-mcp --version` prints the version without starting a server (a started server
waits for an MCP client on stdin). In the agent, call `list_omni_sources` (no key needed),
then `check_omni_providers` to see which providers are configured. Tool errors are returned
per source, not as crashes, so it is safe to call from another agent.

## Optional: browser route

```bash
uv tool install "omni-scraper-mcp[browser] @ git+https://github.com/Trilokx/omni-scraper-mcp"
playwright install chromium
```

In a clone: `uv sync --extra browser && uv run playwright install chromium`.

## Troubleshooting

- `The browser route needs the optional 'browser' extra`: install the extra as above.
- Empty results: check the `errors` list in the result; a source may be rate limited or blocked.
- Nothing happens after `omni-scraper-mcp`: that is normal, it is waiting for an MCP client.
