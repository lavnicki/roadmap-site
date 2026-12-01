# external-links-new-tab — Spec

> Status: approved, 2026-12-01 (owner chose "all external links", "hidden hint for screen readers", "templates only"). ADR-39 (see `design.md`).

## Problem

Every link on the site opens in the same tab. A visitor (usually a recruiter) who clicks the LinkedIn, GitHub, repository or demo button leaves the site and has to press Back to return, losing their place on the page.

## Goal and success metric

Goal: links that leave the site open in a new tab; links inside the site keep opening in the same tab.

Success metric (all of them):

1. On every built page, every `<a>` whose `href` starts with `http://` or `https://` has `target="_blank"` and a `rel` that contains `noopener`.
2. No internal link (`#anchor`, relative path, diagram SVG) has `target`.
3. Every external link carries a visually hidden hint, in the block's language: "(opens in a new tab)" / "(abre em nova guia)".
4. `pytest`, `roadmap eval-leaks`, the publish and the audit stay green.

## Requirements

- **R1 External links open in a new tab**: Given a built page, when an `<a>` points to an absolute `http(s)` URL, then it has `target="_blank"` and `rel` contains `noopener`. Covers the profile links (LinkedIn, GitHub), source code, project repository and demo (home and case page), course credential and infra evidence.
- **R2 Internal links unchanged**: Given a built page, when an `<a>` points to an anchor or a relative path, then it has no `target` attribute.
- **R3 Screen-reader hint**: Given an external link, then its text ends with a visually hidden span (class `sr-only`) with the string `link.new_tab` of the block's language; the visible text does not change.

## Out of scope

- Links inside Markdown content (`content/about*.md`, `content/cases/`). None is external today; revisit if one is added (Open questions).
- Diagram SVG links (internal, same tab).
- Any visual change (the ↗ icon already marks external links).

## Personas and stakeholders

- Visitor / recruiter: reads the site and follows the profile and project links.
- Owner (Lucas): maintains the site.

## Assumptions

- Every external link is rendered by a Jinja template under `templates/partials/`; the Markdown renderer has `html: False` and today produces no external link.

## Open questions

- Should a future external link in Markdown also open in a new tab? Owner: Lucas. Next step: decide when the first one is added (a markdown-it `link_open` rule would cover it).
