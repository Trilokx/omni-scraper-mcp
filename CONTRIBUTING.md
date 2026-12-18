# Contributing

Thanks for improving Omni Scraper.

## Development

See [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) for the project layout, common tasks and
release process.

```bash
uv sync                      # base install plus dev tools; add --extra browser if you work on the browser route
uv run pytest -q --cov       # coverage gate: 60 %
uv run ruff check .
uv run mypy .
```

The commands are identical in PowerShell. Code lives in the `omni_scraper` package. Tests
must pass without network access and without real API keys; mock HTTP with `httpx` or a
fake client (see `tests/`). CI runs tests, lint, type checks, a wheel build and smoke test,
a dependency audit and a full-history secret scan (see [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md#ci)).

## Contribution boundaries

- Do not add TLS/JA3/JA4 fingerprint spoofing, human-mimicry automation or direct
  CAPTCHA-solving code.
- Use official APIs, RSS, authorized provider services and normal browser sessions.
- Keep provider-specific credentials in `.env` or a secret manager.
- Treat scraped content and provider responses as untrusted data.
- Preserve attribution for Last30Days and other upstream projects.
- Add tests for new connectors, parsers, workflow routing and MCP tools.
- Keep public examples, fixtures and docs free of real API keys, personal data, real e-mail addresses and client information. Use `example.invalid` / `example.com`.
- Do not write tests that depend on the current date or time (no hard-coded "recent" dates, no relative-to-now windows); inject the clock or use fixed data that is valid regardless of when it runs.
- New connectors must document their key requirement and terms-of-service notes in `docs/CONNECTORS.md` (see `docs/EXTENDING.md`).

## Pull requests

Describe the problem, the smallest implemented change, verification performed and
known limitations. Avoid unrelated refactors.
