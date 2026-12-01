# link-preview — Design

> Spec: `specs/link-preview/spec.md`. ADR-38.

## Components

| File | Change |
|---|---|
| `static/og/og-image.svg` | Source of the card (1200×627): name, role, one line about the site, the pipeline steps, the URL. Static text only. |
| `scripts/og_image.py` | Dev-only: rasterizes the SVG with Playwright (Chromium) and strips PNG metadata; writes the PNG and the sha256 file. |
| `static/og-image.png`, `static/og/og-image.svg.sha256` | Generated, committed. |
| `templates/base.html` | `og:image*`, `twitter:card`. |
| `src/roadmap/render.py` | Copies `og-image.png` (bytes) to the site root. |
| `src/roadmap/leakscan.py` | `ALLOWED_BINARY_FILES = {"og-image.png"}` and the PNG chunk check. |
| `tests/test_og_image.py` | Tags, PNG size and chunks, sha256 of the source, scan rules. |

## ADRs

### ADR-38: One reviewed binary file, drawn from a tracked text source

- **Context:** link previews need a raster image (networks ignore SVG `og:image`). The leak scan reads every published file as text and blocks unknown types, and text inside pixels cannot be scanned.
- **Options:** (a) no image; (b) a screenshot of the live site taken in CI; (c) a PNG rasterized locally from a tracked SVG, committed, with a hash tying it to the source.
- **Decision:** (c). The text of the image lives in a tracked SVG that `audit-repo` scans with the real forbidden terms; the PNG is allowed only at one path, must be a PNG, and must have no text/EXIF chunks (no hidden metadata). A sha256 file makes CI fail if the source changes without a new PNG. (b) adds a browser to the publish job and would capture live data that changes daily.
- **Consequences:** changing the card needs a local run of `scripts/og_image.py` (Playwright installed locally) and a review of the PNG in the PR. The pixels themselves are reviewed by a person, not by the scanner; the source text is scanned.
