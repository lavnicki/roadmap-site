# theme-toggle — Spec

> Status: approved, 2026-12-01. Extends `specs/i18n-pt-en` (R1–R6, ADR-18..21). ADRs for this feature are ADR-34..36 (see `design.md`).

## Problem

The site has only a dark theme. Readers whose system is in light mode, or who read better on a light page, get a dark page anyway, and there is no way to change it.

## Goal and success metric

Goal: the site follows the reader's system theme by default and offers one control to force light or dark, without adding a script, loosening the CSP or changing the leak protection (ADR-09, ADR-19).

Success metric (all of them):

1. With no saved choice, a system in light mode gets the light theme and a system in dark mode gets the dark theme.
2. The theme button switches the theme; the choice persists across pages and visits.
3. With JavaScript disabled, the site follows the system theme and shows no theme button.
4. Both architecture diagrams are readable in both themes.
5. Main text, muted text, links and every status color meet WCAG AA (4.5:1) against the page and panel backgrounds in both themes, checked by a test.
6. The leak scan, the CSP, the "only `lang.js`" rule, the live audit and the deploy gate behave exactly as before; `pytest` and `roadmap eval-leaks` stay green (100% recall and precision).

## Out of scope

- A third "follow system" option in the button (clearing site data returns to the system theme).
- Theme in the URL (`?theme=`).
- Themes other than light and dark; redesigning the dark theme (its colors stay the same).
- Changing the favicon.

## Personas and stakeholders

- **Reader with a light system** (new): gets a light page without doing anything.
- **Reader with a dark system** (current default): sees exactly what they see today.
- **Reader with a preference**: forces light or dark once; the site remembers it.
- **Owner**: reviews the light palette and the light diagrams in the PR.

## Functional requirements

### R1 — System theme by default
As a reader, I want the site to match my system theme without any action.
- **Given** no saved choice and a system in light mode, **then** every page renders with the light palette and the light diagrams.
- **Given** no saved choice and a system in dark mode, **then** every page renders exactly as today.
- **Given** JavaScript disabled, **then** the same rules apply (pure CSS and `<picture>`), and the theme button is not shown.

### R2 — Theme button
As a reader, I want a button next to EN | PT to switch between light and dark.
- **Given** a page loaded with JavaScript, **then** a theme button appears next to the language toggle on every page, reachable by keyboard, with a visible focus ring.
- **Given** the button, **then** it is a `<button>` whose visible label names the theme it switches to, in the current language: "☀ Light theme" / "☀ Tema claro" while the dark theme is shown, "☾ Dark theme" / "☾ Tema escuro" while the light theme is shown. The label is picked by CSS, so it is right before `lang.js` runs and when the system theme changes. No `aria-pressed` (revision 2026-12-01: a fixed label with `aria-pressed` showed the same text in both themes).
- **When** I press it, **then** the page switches to the other theme without a reload, `<html data-theme>` is set, the diagrams switch to the matching version and the label changes to the other theme.
- **Given** I switch the language, **then** the button label switches language too.

### R3 — Choice is remembered
- **Given** I pressed the button, **then** the choice (`light` or `dark`) is saved in this browser and applied on every page and later visits, whatever the system theme.
- **Given** a saved value that is not `light` or `dark`, **then** it is ignored and the system theme applies.
- **Given** browser storage is blocked, **then** the button still works on the current page; only the memory is lost.
- **Given** the system theme changes while no choice is saved, **then** the page follows it (CSS media query) and the button state updates.

### R4 — Diagrams in both themes
- **Given** a diagram with a light version (`<name>-light.svg`), **then** the page uses `<picture>` with a `(prefers-color-scheme: light)` source and the dark file as fallback; a forced theme picks the matching file; the link around the diagram opens the file being shown.
- **Given** a diagram without a light version, **then** the dark file is shown in both themes (no broken image) and the build does not fail.
- **Given** a light SVG, **then** it is copied to the output only when its page shows the diagram, and it passes the same SVG leak rules (no script, no `foreignObject`, no event handler).

### R5 — Protection unchanged
- **Given** the rendered site, **then** it still contains exactly one `<script src="(../)*lang.js" defer></script>` per page, no inline script, no `on*=` attribute and no other `.js` file; the CSP meta tag is unchanged.
- **Given** the eval suite, **then** every existing case keeps its label and the suite scores 100% recall and precision.

## Non-functional requirements

- **Accessibility:** AA contrast in both themes (R5 of the metric, automated); `color-scheme` set per theme so form controls and scrollbars match; `prefers-reduced-motion` still honored.
- **Flash of wrong theme:** none for readers without a saved choice (pure CSS). For a reader whose saved choice differs from the system, a brief flash before the deferred `lang.js` runs is accepted (ADR-35); theme changes are not animated.
- **Performance:** no extra request except the light diagram, which only a light-theme reader downloads. `lang.js` stays under 3 KB (budget raised from 2 KB, ADR-35).
- **Security:** no new script, no inline script, no change to the CSP, the leak scan or the audit.
- **Public repo:** spec, ADRs, tests and fixtures contain no career text, client or employer names; fixtures use fictitious text.
- **No hand-written numbers:** no counts are added to texts.
- **Language:** artifacts, ADRs and code in English; only PT strings in Portuguese.

## Assumptions

- The light roadmap-site diagram in `docs/assets/roadmap-site-light.svg` matches the current dark one (same 1157×1420 view box).
- The light job-search-agent diagram can be exported from the latest Archify finalize HTML in `.archify/` without re-running the analysis.

## Open questions

- ~~Visible button content~~ — decided 2026-12-01: icon + short text in mono, same size as EN | PT.
- ~~`lang.js` budget~~ — decided 2026-12-01: 3 KB (ADR-35).
- Light palette shades (design "Light palette"): owner approves in the PR from the screenshots.
