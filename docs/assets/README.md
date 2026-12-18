# Assets

All images, diagrams and recordings used in this repository's documentation, with source
and license. Demo data shown in the workflow illustration and animation is fictional
(`example.invalid` URLs, synthetic records); never include credentials, personal data or
local paths.

| File | Description | Type | Source / author | License | Modifications |
|---|---|---|---|---|---|
| `docs/assets/banner.png` | README banner, 1600×800 dark theme | Original | Creative Studio | Same as repository (MIT) | None |
| `docs/assets/social-preview.png` | GitHub social preview, 1280×640 | Original | Creative Studio | Same as repository (MIT) | None |
| `docs/assets/logo.svg` | Project mark, square SVG | Original | Creative Studio | Same as repository (MIT) | None |
| `docs/assets/logo-512.png` | Project mark, 512×512 PNG | Original | Creative Studio | Same as repository (MIT) | None |
| `docs/assets/workflow.png` | Workflow overview, 1600×900; illustrative, fictional demo data | Original illustration, not a product screenshot | Creative Studio | Same as repository (MIT) | None |
| `docs/assets/demo.gif` | Animated workflow overview, 960×540; illustrative, fictional demo data | Original animation, not a product recording | Creative Studio | Same as repository (MIT) | None |
| `assets/omni-scraper-hero.svg` | Legacy hero graphic: central MCP hub connected to public sources and providers | Original SVG | Project maintainers | Same as repository (MIT) | None |
| `docs/assets/src/html/`, `docs/assets/src/brand/`, `docs/assets/src/fonts/` | HTML, SVG and font sources for the showcase assets | Source masters | Creative Studio | Same as repository (MIT); Geist font under SIL OFL 1.1 (`src/fonts/LICENSE-Geist.txt`) | None |

Architecture diagrams are Mermaid source in `README.md` and `docs/ARCHITECTURE.md`; no
binary export is needed.

## Fonts and tools

- **Geist** (SIL Open Font License 1.1, The Geist Project Authors) is used in the rendered
  banner, social preview, workflow visual and icon; the license text is included at
  `docs/assets/src/fonts/LICENSE-Geist.txt`.
- The showcase images were built from the HTML/CSS/SVG sources in `docs/assets/src/` and
  rendered locally; no third-party logos or trademarks are included.

## Trademarks

All product names, logos and brands are property of their respective owners. Use of these
names, logos and brands does not imply endorsement.

## Regenerating

- Workflow visual and animation: edit `docs/assets/src/html/workflow.html` and render it
  with a headless browser using the included Geist font.
- Banner, social preview and icon: edit the matching HTML file in `docs/assets/src/html/`
  (or `src/brand/mark.svg` for the mark) and render at 1600×800, 1280×640 and 512×512.
- Diagrams: Mermaid source lives in the Markdown files; no binary export is needed.
