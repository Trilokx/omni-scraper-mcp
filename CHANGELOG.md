# Changelog

## Unreleased

- Repair `config/routing_rules.json` (was invalid JSON) and add config/RSS tests.
- Remove the domain-specific market-briefing pipeline, provider referral metadata and the
  scheduled provider-drift workflow from the public core; the drift check stays a manual tool.
- Provider drift check: providers without a readable catalog are reported as `skipped`, not as drift.
- Rename `skills/stealth_session.py` to `skills/browser_session.py` and
  `skills/dynamic_evasion.py` to `skills/rate_limiter.py`.
- Make `mypy` clean; run `ruff` and `mypy` from the project environment in CI.
- Rewrite README; add architecture, quickstart, connector, security-model and extending docs.
- Add NOTICE, third-party notices, issue/PR templates and Dependabot configuration.
