# theme-toggle — Tasks

Conventions: run `pytest`, `ruff check .`, `ruff format --check .` before each commit. Commit as `feat(theme): ... (Tn)`. No career text, client or employer names in tests or fixtures; use fictitious text. Spec: `specs/theme-toggle/spec.md`; design and ADR-34..36: `specs/theme-toggle/design.md`.

- [x] T1 Colors to variables, dark values unchanged — covers [R1] — tier: standard
  - files: `static/style.css`, `tests/test_style.py` (new).
  - inputs/outputs: every literal color outside `:root` becomes a variable (design "Components"); computed dark values identical to today.
  - follow: ADR-34.
  - done when: a test finds no hex/`rgb()` literal outside the theme blocks (except the `mask-image` alphas); dark pages look identical (manual diff of screenshots) — test: `pytest tests/test_style.py`.

- [x] T2 Light palette and contrast test — covers [R1, metric 5] — tier: standard — (depends on T1)
  - files: `static/style.css`, `tests/test_style.py`.
  - inputs/outputs: light block under `@media (prefers-color-scheme: light) :root:not([data-theme="dark"])` and `:root[data-theme="light"]`, with `color-scheme: light`; values from design "Light palette".
  - done when: the two light blocks are identical; every pair listed in design "Quality" is ≥ 4.5:1 in both themes — test: `pytest tests/test_style.py`.

- [x] T3 Light diagrams — covers [R4] — tier: standard — [parallel with T1]
  - files: `static/diagrams/roadmap-site-light.svg` (copy of `docs/assets/roadmap-site-light.svg`), `static/diagrams/job-search-agent-light.svg` (Archify `export-svg.mjs … light`, no `--open`, no story/video).
  - done when: both files pass `_ACTIVE_SVG` (no script/foreignObject/handler), view boxes match their dark files, and they read well on a white page — test: `pytest tests/test_leakscan.py` + visual check.

- [x] T4 Render `<picture>` and copy light variants — covers [R4] — tier: standard — (depends on T3)
  - files: `src/roadmap/render.py`, `templates/partials/how_it_works.html`, `templates/partials/page_case.html`, `tests/test_render.py`.
  - inputs/outputs: `-light` stems are not diagrams; light file copied only when its page shows the diagram; `<picture>` + `data-theme-source` + `data-theme-href` only when the light file exists, plain `<img>` otherwise.
  - follow: ADR-36, ADR-12.
  - done when: tests with a temp diagrams dir cover with/without light file and the "copied only when used" rule — test: `pytest tests/test_render.py`.

- [x] T5 Theme button markup and strings — covers [R2] — tier: light — (depends on T1)
  - files: `templates/base.html`, `config/strings.yaml` (`theme.dark`: "Dark theme" / "Tema escuro"), `static/style.css` (`.site-controls`, `.theme-toggle`, mobile), `tests/test_render.py`.
  - inputs/outputs: `.site-controls` wraps the EN | PT group and the `hidden` button; `color-scheme` meta `dark light`; two `theme-color` metas with media. The CSP meta and the script tag are byte-identical to today.
  - done when: both pages contain the hidden button with both language spans; CSP and script assertions unchanged; strings parity test green — test: `pytest tests/test_render.py tests/test_i18n.py`.

- [x] T6 Theme logic in `lang.js` — covers [R2, R3, R4] — tier: strong — (depends on T4, T5)
  - files: `static/lang.js`, `tests/test_render.py` (size budget 2048 → 3072, ADR-35).
  - inputs/outputs: design "`static/lang.js`" pseudocode; storage in try/catch; no URL, no new global, no inline handler.
  - follow: ADR-35, ADR-19.
  - done when: `lang.js` < 3 KB and still the only `.js`; manual checklist in the PR: system light/dark without a choice, forced light on a dark system and vice versa, persistence across pages, storage blocked, no-JS, diagram + link switch, label follows EN | PT — test: `pytest tests/test_render.py tests/test_leakscan.py`.

- [x] T7 Gates unchanged — covers [R5] — tier: standard — (depends on T6)
  - files: none expected (only if a test needs a new fixture, with fictitious text).
  - done when: `pytest` full suite, `roadmap eval-leaks` 100% recall/precision, `git diff main -- src/roadmap/leakscan.py src/roadmap/audit*.py evals/ .github/workflows/` is empty.

- [x] T8 Docs — tier: light — (depends on T6)
  - files: `README.md` ("the only script is `lang.js`, which handles the language and theme toggles"; diagrams need a `-light.svg` export), `specs/i18n-pt-en/spec.md` (revision note pointing here).

- [x] T9 PR, screenshots, publish, live check — covers [all] — tier: strong — (depends on all)
  - Screenshots (or description) of home and case page in light and dark, desktop and mobile; full suite + `roadmap eval-leaks` in the PR. After merge: `git pull --rebase`, `gh workflow run publish.yml -R lavnicki/roadmap-site`, check the live site in both themes and `roadmap audit-live` green.
  - Done 2026-12-01: PR #16 merged and published; owner checked light and dark on the live site.
