# Third-party notices

Omni Scraper MCP is released under the MIT License (see [`LICENSE`](LICENSE)).
The following third-party code is bundled in this repository. Each component keeps its
own license; the license texts are included next to the code.

## Last30Days

- Project: <https://github.com/mvanhorn/last30days-skill>
- Location: `vendor/last30days-skill/`
- Version / commit: 3.25.0 / `349ca444b4fda466e74d471dffa2aff36bb997f1`
- Copyright (c) 2026 Matt Van Horn
- License: MIT. Full text: [`vendor/last30days-skill/LICENSE`](vendor/last30days-skill/LICENSE)
- Use: run as a subprocess by `omni_scraper/connectors/public_sources/runner.py`; Omni parses its JSON
  output. Vendoring details and update procedure: [`vendor/last30days-skill/VENDORED.md`](vendor/last30days-skill/VENDORED.md). The tree is also shipped inside the wheel and sdist (`omni_scraper/vendor/last30days-skill/`), together with its license files.

## bird-search (inside Last30Days)

- Location: `vendor/last30days-skill/skills/last30days/scripts/lib/vendor/bird-search/`
- Copyright (c) 2025 Peter Steinberger
- License: MIT. Full text: [`LICENSE`](vendor/last30days-skill/skills/last30days/scripts/lib/vendor/bird-search/LICENSE)

## Other bundled components

Other files below `vendor/last30days-skill/` are covered by the Last30Days license above
unless a nested license file says otherwise. If you find a bundled file without
correct attribution, please open an issue.

## Services and runtime dependencies (not bundled)

Bright Data, Apify, ScrapeCreators, OpenRouter and TypeSafe are third-party services that
you access with your own credentials; their names and marks belong to their owners.
Python dependencies are installed from PyPI under their own licenses (see `uv.lock`).
