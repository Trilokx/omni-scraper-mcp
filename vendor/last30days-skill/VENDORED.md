# Vendored Last30Days

| Field | Value |
|---|---|
| Upstream | https://github.com/mvanhorn/last30days-skill |
| Pinned version | 3.25.0 |
| Pinned commit | `349ca444b4fda466e74d471dffa2aff36bb997f1` |
| License | MIT (see `LICENSE`, Copyright (c) 2026 Matt Van Horn) |
| Vendored on | 2026-09-20 |
| Nested third-party code | `skills/last30days/scripts/lib/vendor/bird-search/` (MIT, Copyright (c) 2025 Peter Steinberger, own `LICENSE`) |

Machine-readable lines used by `tools/vendor_status.py`:

- Commit: `349ca444b4fda466e74d471dffa2aff36bb997f1`
- Version: 3.25.0

## What is vendored

Only the runtime skill tree plus the upstream license, configuration reference and
project metadata. Omni Scraper does **not** import this code: the adapter
`omni_scraper/connectors/public_sources/runner.py` starts
`skills/last30days/scripts/last30days.py` as a subprocess and parses its JSON output.
The tree is bundled into the wheel as `omni_scraper/vendor/last30days-skill/`.

## Local modifications

None. Keep it that way: changes belong upstream, so that an update is a plain copy.

## Strategy

The copy stays vendored (no submodule, no pip dependency) so that a source checkout, a
`uvx` install and the wheel all behave identically and offline-capable. The cost is size
(about 17 MB) and a manual update step.

## Update procedure

See [`docs/MAINTENANCE.md`](../../docs/MAINTENANCE.md#updating-the-vendored-last30days).
Upstream has moved to a newer major version than the pinned 3.25.0, so an update is a
deliberate task with a test run, not a routine bump.
