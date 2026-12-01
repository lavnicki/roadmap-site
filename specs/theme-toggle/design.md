# theme-toggle — Design

> Spec: `specs/theme-toggle/spec.md`. ADR-34..36.

## Overview

Three layers, each one working without the next:

1. **CSS (no JS):** every color in `static/style.css` becomes a custom property. `:root` keeps today's dark values. A light block applies when the system is light and the reader has not forced dark, or when the reader forced light.
2. **HTML (no JS):** diagrams are `<picture>` elements whose light source has `media="(prefers-color-scheme: light)"`. The theme button is rendered `hidden`.
3. **`lang.js`:** reads the saved choice, sets `<html data-theme>`, retargets the diagram sources and links, updates `meta[name=theme-color]`, shows and wires the button.

## Components

### `static/style.css`

- Replace every literal color outside the theme blocks with a variable: `#cbd5e1` → `--text-2`, `#67e8f9` → `--link-hover`, `#05070d` → `--diagram-bg`, the backdrop tints → `--glow-1`/`--glow-2`, `rgba(11, 18, 34, 0.85)` → `--prompt-bg`, the hero output node fill → `--node-out`, the tag border → `--tag-line`, `--on-accent` for text on the cyan pill (today `var(--bg)`). `#000`/`rgba(0,0,0,…)` inside `mask-image` stay (alpha only, not a color the reader sees).
- Structure:

```css
:root { color-scheme: dark; --bg: #070b14; … }            /* dark, unchanged values */
@media (prefers-color-scheme: light) {
  :root:not([data-theme="dark"]) { color-scheme: light; --bg: …; … }   /* LIGHT BLOCK */
}
:root[data-theme="light"] { color-scheme: light; --bg: …; … }          /* same LIGHT BLOCK */
```

  A separate `:root[data-theme="dark"]` block is not needed: `:not([data-theme="dark"])` already keeps the dark defaults when the reader forces dark on a light system. The light block is written twice (CSS has no way to share it without a preprocessor); a test asserts both copies declare identical properties.
- Theme switches are not animated (`html` has no color transition).

### Light palette (proposal, AA checked by test)

| Variable | Dark (today) | Light |
|---|---|---|
| `--bg` | `#070b14` | `#f8fafc` |
| `--bg-2` | `#0b1222` | `#eef2f7` |
| `--panel` | `rgba(17,25,45,.72)` | `rgba(255,255,255,.82)` |
| `--panel-solid` | `#111a2e` | `#ffffff` |
| `--line` / `--line-2` | `#1f2a44` / `#2b3a5c` | `#dbe3ee` / `#c3cfdf` |
| `--text` | `#e6edf7` | `#0f172a` |
| `--text-2` | `#cbd5e1` | `#334155` |
| `--muted` | `#94a3b8` | `#475569` |
| `--cyan` | `#22d3ee` | `#0e7490` |
| `--violet` | `#a78bfa` | `#6d28d9` |
| `--green` | `#34d399` | `#047857` |
| `--amber` | `#fbbf24` | `#92400e` |
| `--link-hover` | `#67e8f9` | `#155e75` |
| `--diagram-bg` | `#05070d` | `#ffffff` |

### Templates

- `base.html`: `<meta name="color-scheme" content="dark light">`; two `theme-color` metas with `media="(prefers-color-scheme: dark|light)"`; a `.site-controls` wrapper (fixed, top right) holding the existing `.lang-toggle` group and a new button:

```html
<button type="button" class="theme-toggle" data-theme-toggle hidden>
  <span class="theme-to-light"><span aria-hidden="true">☀</span> <span data-lang="en">Light theme</span><span data-lang="pt" hidden>Tema claro</span></span>
  <span class="theme-to-dark"><span aria-hidden="true">☾</span> <span data-lang="en">Dark theme</span><span data-lang="pt" hidden>Tema escuro</span></span>
</button>
```

  The labels come from `config/strings.yaml` keys `theme.to_light` and `theme.to_dark` (EN and PT). The label shows the theme the button switches to. CSS shows `.theme-to-light` while dark is shown and `.theme-to-dark` while light is shown, using the same selectors as the palette, so the label needs no JS and follows a live system change. Language switching reuses the existing `data-lang` mechanism. The hidden label is `display: none`, so it is out of the accessible name.
- `how_it_works.html` / `page_case.html` (diagram, only when a light file exists):

```html
<a href="diagrams/x.svg" data-theme-href>
  <picture>
    <source srcset="diagrams/x-light.svg" media="(prefers-color-scheme: light)" data-theme-source>
    <img src="diagrams/x.svg" …>
  </picture>
</a>
```

  `.diagram picture { display: block; }` so the image keeps its current layout.

### `src/roadmap/render.py`

- `available` ignores stems ending in `-light` (they are variants, not diagrams).
- For each used diagram, pass `diagram_light` / `home_diagram_light` to the template when `<name>-light.svg` exists, and copy it next to the dark one.

### `static/lang.js` (extended, same file)

```text
theme = localStorage "theme" if it is "light" or "dark", else null (try/catch)
applyTheme(theme):
  if theme: html.dataset.theme = theme else delete html.dataset.theme
  effective = theme || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark")
  [data-theme-source].media = theme ? (theme === "light" ? "all" : "not all") : "(prefers-color-scheme: light)"
  [data-theme-href].href   = the file matching `effective` (dark src ↔ light srcset)
  meta theme-color          = matching color (only when forced)
  [data-theme-toggle].hidden = false   (label is chosen by CSS)
click: next = effective === "dark" ? "light" : "dark"; applyTheme(next); save (try/catch)
matchMedia change listener: if no saved choice, applyTheme(null)
```

No network, no new globals, no `eval`, no inline handler (listeners only).

### Diagrams

- `static/diagrams/roadmap-site-light.svg`: copy of `docs/assets/roadmap-site-light.svg`.
- `static/diagrams/job-search-agent-light.svg`: `node ~/.claude/skills/archify/bin/export-svg.mjs .archify/architecture-job-search-agent-20261201-1300/job-search-agent.html <out>.svg light` (no `--open`, no story/video). Check that the view box matches the dark file and that the leak scan passes.

## Flow

1. Reader without a saved choice: CSS + `<picture>` pick the theme from the system; `lang.js` only shows the button with the right state.
2. Reader presses the button: `data-theme` set, CSS switches immediately, diagram `source.media` retargeted (browser reloads the picture), choice saved.
3. Next page: `lang.js` (deferred) applies the saved choice right after parsing.

## Quality and observability

- New tests: contrast (parse the three variable sets from `style.css`, compute WCAG ratios for text, `--text-2`, muted, links and each status color against `--bg`, `--bg-2` and `--panel-solid`, and the pressed toggle text on `--cyan`; all ≥ 4.5); no literal colors outside the theme blocks; the two light blocks are identical; rendered pages contain the hidden theme button and `color-scheme` meta; diagrams render as `<picture>` when a light file exists and as plain `<img>` otherwise; light SVGs are copied only when used; `lang.js` under 3 KB and has no URL.
- Existing gates untouched: `tests/test_leakscan.py`, `tests/test_leak_evals.py`, `roadmap eval-leaks`, `tests/test_content.py` (control characters in CSS/templates; `◐` is printable).

## Security and governance

The CSP, the script regex, the SVG rules, the audit and the deploy gate are not edited. The only code that changes behavior is `lang.js`, inside the same constraints (same-origin, no URL, no inline). The light SVGs go through the same SVG scan as the dark ones.

## ADRs

### ADR-34: Theme by CSS custom properties; system first, forced by `data-theme`

- **Context:** the site must follow the system theme without JS and allow a forced theme without a flash for most readers.
- **Decision:** all colors are custom properties; dark values on `:root`; the light set under `@media (prefers-color-scheme: light) :root:not([data-theme="dark"])` and under `:root[data-theme="light"]`. JS only sets `data-theme`.
- **Alternatives:** two stylesheets switched by JS (needs JS for the default, flash for everyone); a `light-dark()`-only palette (cannot be forced per page without the same attribute trick, and older browsers lack it).
- **Consequences:** no-JS readers get the system theme; the light block is duplicated, guarded by a parity test.

### ADR-35: Theme logic lives in the existing deferred `lang.js`; a short flash for overriders is accepted

- **Context:** ADR-19 allows one same-origin, deferred script; an inline `<head>` script would remove the flash but is forbidden, and removing `defer` would change the leak-scan rule.
- **Decision:** extend `lang.js`; keep `defer`; accept a brief flash only when a saved choice differs from the system; raise the `lang.js` size budget from 2 KB to 3 KB.
- **Alternatives:** inline head script (violates ADR-19); a second script file (violates "only `lang.js`"); a non-deferred `lang.js` (changes the scan regex; rejected to keep the gate identical).
- **Consequences:** zero change to CSP and scanner; theme changes are not animated so the flash is a single repaint.

### ADR-36: Diagrams get a light variant via `<picture>`, retargeted by JS when forced

- **Context:** the Archify SVGs carry their own colors; an `<img>` SVG cannot see the page's `data-theme`.
- **Decision:** a `<name>-light.svg` next to each diagram; `<picture>` with a `prefers-color-scheme: light` source; `lang.js` sets the source `media` to `all` / `not all` when a theme is forced and updates the link. A missing light file falls back to the dark diagram. Diagrams stay in English (ADR-20).
- **Alternatives:** CSS filter `invert()` (wrong colors, unreadable accents); inline SVG with CSS variables (large HTML, and the SVG would join the HTML scan path).
- **Consequences:** one extra file per diagram, downloaded only by light readers; diagram regeneration must export both themes (README note).

## Risks

- `source.media` changes may not trigger a re-pick in every browser → fallback: also reset `img.src`'s `srcset` selection by re-assigning `source.srcset`; verified manually in Chromium and Firefox.
- Archify light export differs in size from the dark file → template keeps the `width`/`height` of the dark one only if the view boxes match; checked in T3.
