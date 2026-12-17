# Maintenance

Provider MCPs, actor catalogs, endpoints and upstream repositories change independently
of this repository. Omni Scraper keeps a committed snapshot and offers a **manual** drift
check. There is no scheduled workflow and no provider secret is stored in GitHub.

## Committed state

- `config/provider_registry.json`: public endpoints, capabilities, workflows, skills and docs.
- `config/provider_snapshots.json`: tool counts, sorted tool-name hashes, upstream commits
  and check timestamps.

## Drift check (manual)

Providers without credentials are compared as far as possible; run it with the keys you
have configured in `.env`.

```bash
uv run python -m scripts.check_provider_drift
```

PowerShell: the same command. To make a non-zero exit code on drift:

```bash
OMNI_DRIFT_STRICT=1 uv run python -m scripts.check_provider_drift
```

```powershell
$env:OMNI_DRIFT_STRICT = "1"; uv run python -m scripts.check_provider_drift
```

The same check is available as the `check_provider_drift` MCP tool and
`python cli.py provider-drift`. Without credentials a provider catalog cannot be read,
so a reported difference may only mean that nothing could be fetched; treat results from
an unconfigured run with care.

## Refresh the snapshot

```bash
uv run python -m scripts.update_provider_snapshots
```

Review the diff before committing. A changed hash can mean a new, removed or renamed tool,
or a provider-side change.

## Suggested cadence

| Cadence | Action |
|---|---|
| Monthly | Run the drift check locally and review provider release notes |
| On provider release | Refresh snapshots and update capability metadata |
| On Last30Days release | Update the vendored copy (see `vendor/last30days-skill/VENDORED.md`) and run the full test suite |
| On breaking MCP change | Update the adapter and add a regression test |

## What stays manual

- terms-of-service and pricing changes of providers;
- API-key scopes and account permissions;
- provider deprecations that keep a tool name but change semantics;
- deciding whether a new provider capability belongs in the curated tool surface.
