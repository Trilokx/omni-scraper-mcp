# Maintenance

Provider MCPs, actor catalogs, endpoints and the vendored upstream engine change
independently of this repository. Omni Scraper keeps a committed snapshot and offers a
**manual** drift check. There is no scheduled workflow and no provider secret is stored in
GitHub.

## Committed state

- `omni_scraper/config/provider_registry.json`: public endpoints, capabilities, workflows, skills and docs.
- `omni_scraper/config/provider_snapshots.json`: tool counts, sorted tool-name hashes, upstream commits
  and check timestamps.

## Drift check (manual)

Providers without credentials are reported as `skipped` (catalog not compared); only real
catalog or upstream-commit differences count as drift.

```bash
uv run python -m omni_scraper.scripts.check_provider_drift
# same check: `omni-scraper provider-drift` or the `check_provider_drift` MCP tool
```

For a non-zero exit code on drift:

```bash
OMNI_DRIFT_STRICT=1 uv run python -m omni_scraper.scripts.check_provider_drift
```

```powershell
$env:OMNI_DRIFT_STRICT = "1"; uv run python -m omni_scraper.scripts.check_provider_drift
```

The logic is covered offline by `tests/test_drift_script.py` (fake gateway, no network).

## Refresh the snapshot

```bash
uv run python -m omni_scraper.scripts.update_provider_snapshots
```

Review the diff before committing. A changed hash can mean a new, removed or renamed tool,
or a provider-side change.

## Updating the vendored Last30Days

Current pin: version 3.25.0, commit `349ca444b4fda466e74d471dffa2aff36bb997f1`
(see `vendor/last30days-skill/VENDORED.md`). The copy is unmodified upstream, so an update
is a plain replacement. The engine requires a Python 3.12+ interpreter on `PATH` (or
`LAST30DAYS_PYTHON`); the Omni package itself supports Python 3.11.5+.

1. Check where upstream is: `python tools/vendor_status.py` (read-only, uses the public GitHub API).
2. Read the upstream changelog between the pinned and the new version. The pinned 3.25.0 is a
   major version behind, so expect breaking changes in CLI flags and JSON output.
3. Replace the tree (keep `VENDORED.md`):

   ```bash
   git clone https://github.com/mvanhorn/last30days-skill.git /tmp/last30days-new
   git -C /tmp/last30days-new checkout <tag-or-commit>
   rsync -a --delete --exclude VENDORED.md \
     /tmp/last30days-new/{LICENSE,CONFIGURATION.md,pyproject.toml,skills} vendor/last30days-skill/
   ```

   (Windows: use `robocopy` or copy the same four entries manually.)
4. Update `VENDORED.md` (version, commit, date) and `THIRD_PARTY_NOTICES.md` /
   `docs/ATTRIBUTION.md` when the commit or nested licenses changed. Check for new `LICENSE`
   files: `find vendor -iname 'LICEN*'`. `tests/test_vendor_tooling.py` fails when a bundled
   license is not named in the notices.
5. Verify the adapter against the new engine: `uv run pytest -q`, then a smoke run with the
   engine's own mock mode through `run_last30days` (`mock=true`) and `last30days_status`.
6. Adjust `omni_scraper/connectors/public_sources/runner.py` if flags or output changed, and
   add a regression test.
7. Open a PR; mention the version jump and any behaviour change in `CHANGELOG.md`.

Why vendored and not a submodule or dependency: a checkout, a `uvx` install and the wheel
behave identically and need no extra clone step. The cost is size (about 17 MB) and this
manual procedure.

## Quality gates

| Gate | Where | Notes |
|---|---|---|
| Tests | CI matrix: Python 3.11, 3.12, 3.13 on Ubuntu, 3.12 on macOS | Offline, no browser |
| Coverage | `fail_under = 60` in `pyproject.toml` | Measured: about 65 % at 0.1.0. The gate sits below the measured value so refactors do not flap; raise it when coverage rises. Provider adapters and the MCP dispatch are the weakest areas |
| Lint and types | `ruff check .`, `mypy .` | Zero findings expected |
| Package smoke test | CI job `package` | `uv build`, install the wheel into a clean venv, run both entry points, assert Playwright is not installed |
| Dependency audit | CI job `audit` (`pip-audit` on the exported lock file, blocking) | A new advisory fails CI on purpose: bump the dependency (`uv lock --upgrade-package <name>`) or, if no fix exists, document and temporarily ignore that advisory id in the workflow |
| Updates | Dependabot: `uv`, `pip` (requirements files), `github-actions`, weekly | Review grouped PRs; `uv.lock` is the source of truth for CI |

## Suggested cadence

| Cadence | Action |
|---|---|
| Monthly | Run the drift check locally; review provider release notes; run `python tools/vendor_status.py` |
| On provider release | Refresh snapshots and update capability metadata |
| On Last30Days release | Follow the update procedure above |
| On breaking MCP change | Update the adapter and add a regression test |

## What stays manual

- terms-of-service and pricing changes of providers;
- API-key scopes and account permissions;
- provider deprecations that keep a tool name but change semantics;
- deciding whether a new provider capability belongs in the curated tool surface;
- GitHub repository settings (description, topics, releases).
