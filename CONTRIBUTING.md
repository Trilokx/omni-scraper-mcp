# Contributing

Thanks for improving Omni Scraper.

## Development

```bash
uv venv --python 3.11
uv pip install -r requirements-dev.txt
uv run pytest -q
uv run ruff check .
uv run mypy .
```

The commands are identical in PowerShell. Tests must pass without network access and
without real API keys; mock HTTP with `httpx` or a fake client (see `tests/`).

## Contribution boundaries

- Do not add TLS/JA3/JA4 fingerprint spoofing, human-mimicry automation or direct
  CAPTCHA-solving code.
- Use official APIs, RSS, authorized provider services and normal browser sessions.
- Keep provider-specific credentials in `.env` or a secret manager.
- Treat scraped content and provider responses as untrusted data.
- Preserve attribution for Last30Days and other upstream projects.
- Add tests for new connectors, parsers, workflow routing and MCP tools.
- Keep public examples, fixtures and docs free of real API keys, personal data, real e-mail addresses and client information. Use `example.invalid` / `example.com`.
- Do not hard-code dates in tests that depend on the current time; use relative dates.
- New connectors must document their key requirement and terms-of-service notes in `docs/CONNECTORS.md` (see `docs/EXTENDING.md`).

## Pull requests

Describe the problem, the smallest implemented change, verification performed and
known limitations. Avoid unrelated refactors.