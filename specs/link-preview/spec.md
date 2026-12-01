# link-preview — Spec

> Status: approved, 2026-12-01 (owner chose "generated card"). ADR-38 (see `design.md`).

## Problem

The site has no `og:image`. A post on LinkedIn (or any network that reads Open Graph) shows the link with no image, so the post that announces the site looks broken or empty.

## Goal and success metric

Goal: every page has a large preview image, without adding a script, loosening the CSP or weakening the leak protection (ADR-09).

Success metric (all of them):

1. The home and the case pages have `og:image` (absolute URL), `og:image:width` 1200, `og:image:height` 627, `og:image:alt`, and `twitter:card` `summary_large_image`.
2. The image is a 1200×627 PNG on the live site and shows the name, role and what the site is.
3. The leak scan accepts exactly one binary file, `og-image.png`, and only when it is a PNG with no text or EXIF metadata; any other binary file still blocks the deploy.
4. The PNG cannot drift from its reviewed source: changing the source without regenerating the PNG fails CI.
5. `pytest`, `roadmap eval-leaks` (100% recall and precision), the publish and the audit stay green.

## Requirements

- **R1 Preview tags**: Given any rendered page, then its `<head>` has the tags of metric 1; the image URL is `base_url` + `og-image.png`; the alt text is in English.
- **R2 Reviewed source**: The image is drawn from `static/og/og-image.svg` (text, tracked, covered by `audit-repo`) and rasterized by `scripts/og_image.py`; the script writes `static/og-image.png` and `static/og/og-image.svg.sha256` (sha256 of the source).
- **R3 One allowed binary**: Given the built site, when a file has a suffix outside `allowed_file_suffixes`, then the deploy is blocked, except `og-image.png` at the site root, which must start with the PNG signature and contain no `tEXt`, `iTXt`, `zTXt` or `eXIf` chunk.
- **R4 No drift**: Given the repository, when the sha256 of `static/og/og-image.svg` differs from `static/og/og-image.svg.sha256`, then CI fails.

## Out of scope

- One image per page or per language (the same image serves EN and PT; the toggle is client-side).
- Generating the PNG in CI (Playwright is not a dependency of this project).
