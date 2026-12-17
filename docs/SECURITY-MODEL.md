# Security model

## Assets and trust

| Item | Trust |
|---|---|
| The MCP client and the operator | Trusted. The server runs locally with the operator's permissions. |
| Scraped pages, feeds, social posts, provider output | **Untrusted data.** May contain prompt injection. |
| Provider endpoints | Trusted only for the data they return; credentials are scoped per provider. |

## Controls

- **Local stdio only.** The server opens no network listener.
- **Credentials in `.env` or the client's `env` block.** Loaded locally, never committed (`.env` is git-ignored). `check_omni_providers` reports status without echoing secrets.
- **Token redaction.** `omni_scraper.connectors.http.redact()` masks `token`/`key`/`secret`/`password`/`sig`-style query parameters, `user:pass@` URL credentials, `Bearer` values, `Authorization`/`X-Api-Key` header lines and any value currently configured as a secret. It is applied to HTTP errors and retry logs, Bright Data and remote-MCP connection errors, every MCP tool error and all MCP tool output. `redact_headers()` does the same for header mappings. Covered by `tests/test_redact.py`.
- **Untrusted-content rule.** Server instructions and tool descriptions tell the agent to treat all collected content as data. Bright Data's untrusted-content markers are stripped, not obeyed.
- **No active evasion.** No CAPTCHA solving, fingerprint spoofing or human mimicry. Contributions of that kind are rejected.
- **Cookie consent.** Browser-cookie access in Last30Days is off by default. `allow_browser_cookies=true` is an explicit per-call opt-in and should only be used for your own accounts.
- **Bounded output.** Limits are clamped (`limit` 1-100) and each source failure is isolated.

## Known limitations

- Redaction is pattern- and value-based, not a guarantee: an unusual secret format that is neither configured nor named like a credential could pass through. Do not paste raw logs into public issues without a look.
- Prompt injection cannot be fully prevented by the server. Run agents with least privilege and do not let collected text trigger actions without confirmation.
- Vendored Last30Days contains its own browser-cookie extraction code; review `vendor/` and `NOTICE` before enabling it.
- Provider tools exposed through `call_provider_tool` run with your provider account permissions and may incur cost.

## Reporting

See [`SECURITY.md`](../SECURITY.md).
