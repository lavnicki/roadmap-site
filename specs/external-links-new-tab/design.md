# external-links-new-tab — Design

> Spec: `specs/external-links-new-tab/spec.md`

## Overview

```mermaid
flowchart LR
  S[config/strings.yaml<br/>link.new_tab en/pt] --> T[templates/partials/*.html<br/>external &lt;a&gt; + target + sr-only span]
  C[static/style.css<br/>.sr-only] --> P[dist pages]
  T --> P
  P --> Q[tests/test_render.py<br/>every http&#40;s&#41; link checked]
```

No new code path: the change is in the templates, one string pair and one CSS rule.

## Components

| File | Change |
|---|---|
| `config/strings.yaml` | new key `link.new_tab` in `en` ("(opens in a new tab)") and `pt` ("(abre em nova guia)") |
| `static/style.css` | new `.sr-only` rule (standard visually hidden pattern) |
| `templates/partials/hero.html` | profile links |
| `templates/partials/how_it_works.html` | source code button |
| `templates/partials/project_card.html` | demo and repository buttons |
| `templates/partials/page_case.html` | demo button |
| `templates/partials/course_list.html` | credential link |
| `templates/partials/how_it_runs.html` | evidence link |
| `tests/test_render.py` | new test over the built site |

Each external `<a>` becomes, e.g.:

```html
<a class="button" href="{{ link.url }}" target="_blank" rel="noopener">{{ link.label }} <span aria-hidden="true">&#8599;</span><span class="sr-only"> {{ t["link.new_tab"] }}</span></a>
```

The `sr-only` span goes last, after the ↗ icon, with a leading space inside the span.

## Security and governance

- `rel="noopener"` stays on every `target="_blank"` link (blocks `window.opener`). `noreferrer` is not added: the targets are the owner's own profiles and repositories, and the referrer does no harm.
- The CSP is unchanged (no script, no inline style).
- The leak scan reads `href` and visible text; the new string has no private data.

## Cost estimate

Zero runtime cost; one small PR.

## ADRs

### ADR-39: External links open in a new tab, with a hidden hint

- **Context**: all links opened in the same tab; visitors left the site when following the profile or project links.
- **Options**: (a) only LinkedIn/GitHub; (b) every external link in the templates; (c) (b) plus a markdown-it rule for Markdown content.
- **Decision**: (b). Each external `<a>` in the templates gets `target="_blank"`, keeps `rel="noopener"`, and gets a `sr-only` span with `link.new_tab` (WCAG G201: warn users when a link opens a new window).
- **Consequences**: consistent behavior on every ↗ link; a test fails if a new external link in a template misses `target`. Markdown links are not covered (no external one exists today; open question in the spec).

## Risks

- A future template adds an external link without `target` → caught by the new test (it checks every built page).
- A future Markdown external link → not caught; listed under Open questions in the spec.
