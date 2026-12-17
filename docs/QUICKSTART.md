# Quickstart

Requirements: Python 3.11+ and [uv](https://docs.astral.sh/uv/). macOS, Linux and Windows are supported; commands are shown for bash and PowerShell where they differ.

## 1. Install

```bash
git clone https://github.com/Trilokx/omni-scraper-mcp.git
cd omni-scraper-mcp
uv venv --python 3.11
uv pip install -r requirements.txt
```

Optional browser path (Standard Path for URL queries):

```bash
uv run playwright install chromium
```

## 2. Try it without keys

```bash
uv run python cli.py sources
uv run python cli.py run --query "model context protocol" \
  --sources hackernews,arxiv,github,rss --no-evaluate --no-heavy
```

PowerShell: replace the trailing `\` with a backtick or write the command on one line.

Hacker News, arXiv, GitHub (public search), RSS, Polymarket, Techmeme and Stocktwits need no key. Without `OPENROUTER_API_KEY` evaluation uses a local heuristic.

## 3. Configure (optional)

```bash
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
```

Fill in only the providers you use. See [CONNECTORS.md](CONNECTORS.md).

## 4. Connect an MCP client

The command is the same everywhere: start `mcp_server.py` through `uv` in the checkout.

**Claude Code**

```bash
claude mcp add omni-scraper -- uv run --directory /path/to/omni-scraper-mcp python mcp_server.py
```

**Claude Desktop** (`claude_desktop_config.json`) and **Cursor** (`.cursor/mcp.json`)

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

On Windows use a path such as `C:\\path\\to\\omni-scraper-mcp` inside JSON. If the client cannot find `uv`, use its absolute path as `command`.

## 5. Verify

Ask the agent to call `list_omni_sources` (no key needed), then `check_omni_providers` to see which providers are configured. For automated use (for example from another agent), the keyless sources work out of the box and tool errors are returned per source, not as crashes.

## Troubleshooting

- `ModuleNotFoundError`: run the server through `uv run --directory <repo>` so the project root is the working directory.
- Empty results: check the `errors` list in the result; a source may be rate limited or blocked.
- Standard path errors: install Chromium with `uv run playwright install chromium`.
