# i18n-pt-en — Design

## Overview

```mermaid
flowchart LR
  subgraph Sheet["Google Sheet (Publico tab)"]
    EN["nome_en / descricao_en"]
    PT["nome_pt / descricao_pt (cols P, Q)"]
  end
  subgraph Repo
    CFG["config/site.yaml (+ pt block)"]
    STR["config/strings.yaml (en + pt)"]
    MD["content/*.md + *.pt.md"]
  end
  Sheet --> parse --> transform --> JSON["data/published.json (+ *_pt fields)"]
  JSON --> render
  CFG --> render
  STR --> render
  MD --> render
  render --> HTML["index.html / cases/*.html: EN block + PT block (hidden)"]
  JS["static/lang.js"] --> HTML
  HTML --> scan["leak scan (both blocks + script allowlist)"] --> Pages["GitHub Pages"]
```

Each page is rendered twice by the same templates, once per language, into two sibling blocks inside `<main>`. The PT block is `hidden`. `lang.js` reads the language (URL, then storage, then EN), un-hides the toggle and shows one block.

## Components

| Component | Change |
|---|---|
| `src/roadmap/extract.py` | Range `Publico!A1:O` → `Publico!A1:Q`. |
| `src/roadmap/parse.py` | `PUBLICO_HEADER` gains `nome_pt`, `descricao_pt`. A header equal to the first 15 names (old layout) is still accepted; PT fields are then `None`. Any other header is still an error. |
| `src/roadmap/models.py` | `PublicoRow`: `nome_pt: str \| None`, `descricao_pt: str \| None`. Published models: `Competency.name_pt`, `Competency.description_pt`, `Course.name_pt`, `Module.name_pt`, `Project.title_pt`, `Project.description_pt`, all `str \| None = None`. |
| `src/roadmap/transform.py` | Copies the PT fields; collects one `Issue` with severity `warning` per published row and missing PT field. |
| `src/roadmap/config.py` | `SiteConfig.pt: SiteConfigPt \| None` with `headline`, `summary`, `languages`. Missing → EN fallback + warning. |
| `config/strings.yaml` (new) | UI string catalog: `en:` and `pt:` maps with identical keys (section titles, eyebrows, KPI labels, status labels, footer, skip link, toggle label, figcaptions, diagram alt texts, "How this site works" steps). |
| `src/roadmap/i18n.py` (new) | `load_strings(path) -> dict[str, dict[str, str]]` (validates identical keys); `localized(obj, field, lang) -> str` (returns `<field>_pt` when `lang == "pt"` and it is non-empty, else `<field>`); number/date formatters per language. |
| `src/roadmap/render.py` | Renders each page body once per language with `lang` and `t` (strings for that language) in the context; reads `about.pt.md` and `cases/<id>.pt.md` with EN fallback + warning; `render_weekly_svg(data.weekly, lang)`; copies `static/lang.js`. |
| `templates/base.html` | Toggle markup (hidden by default), `<script src="{root}lang.js" defer>`, CSP meta (ADR-19), `data-title-en` / `data-title-pt` on `<html>`. |
| `templates/index.html`, `case.html` | Body moved to `partials/page_index.html` / `partials/page_case.html`, included twice: `<div class="lang-block" data-lang="en" lang="en">` and `<div class="lang-block" data-lang="pt" lang="pt-BR" hidden>`. Every hard-coded string becomes `t.<key>`; every sheet-derived string goes through `localized`. |
| `static/lang.js` (new) | About 40 lines, no dependencies. See flow below. |
| `src/roadmap/leakscan.py` | New rule: script allowlist for HTML (ADR-19). |
| `evals/` | New labelled cases: inline script, foreign `src`, `onclick=` in HTML, forbidden term only in the PT block, clean page with the allowed `lang.js` (must not be flagged). |
| `content/about.pt.md`, `content/cases/job-search-agent.pt.md` (new) | PT text. |
| `content/about.md`, `templates/partials/how_it_works.html` | "no JavaScript" → "only script: a language toggle; no cookies, no tracking"; update the leak-case count. |
| `.github/workflows/publish.yml` | Writes the translation warnings into `$GITHUB_STEP_SUMMARY` (the step does not fail). |

## Data model

`data/published.json` gains the optional `*_pt` fields listed above (`null` when missing). The snapshot stays backward compatible: an old snapshot without them still validates, because the fields default to `None`.

Sheet: `Publico` columns P = `nome_pt`, Q = `descricao_pt`. Both are public columns, governed by the same `publicar` allowlist as `nome_en` / `descricao_en`.

## Flow and orchestration

No new workflow. Publish (06:00 BRT) and audit (07:00 BRT) are unchanged, except for the job summary of translation warnings.

`lang.js` flow:
1. `lang = url ?lang (en|pt)` → else `localStorage["lang"]` (try/catch) → else `"en"`.
2. Show `[data-lang=lang]`, hide the other block; set `document.documentElement.lang` (`en` / `pt-BR`); set `document.title` from `data-title-<lang>`; set `aria-pressed` on the buttons; un-hide the toggle.
3. On click: apply the language, save it (try/catch), `history.replaceState` with `?lang=pt` or without `lang`, keeping the other params and the hash.
4. When `lang=pt` and the URL has a hash, map `#x` to `#x-pt` and scroll to it.

Ids: the EN block keeps today's ids; in the PT block every id and every `aria-labelledby`/`href="#…"` reference gets a `-pt` suffix (a template macro `id(name)` does it).

## Quality and observability

- Tests: string catalog keys equal in EN/PT; `localized` fallback; parse accepts 15 and 17 columns and rejects others; transform warnings; render produces both blocks, unique ids and the allowed script tag only; PT formatting; content rules over `*.pt.md`; the leak scan blocks a forbidden term placed only in the PT block; the script allowlist.
- Evals: the new cases above; the suite stays at 100% recall and precision; the diagram/about case count is updated (T28 test).
- Observability: translation warnings in the publish log and job summary.

## Security and governance

- The PT text comes from the same allowlisted rows and the same repo review, and passes the same pre-deploy scan, live audit and repo audit (R5).
- CSP meta tag: `default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; base-uri 'none'; form-action 'none'`.
- `localStorage` stores only `"en"` or `"pt"`. No cookies.

## Cost estimate

Zero runtime cost. Effort: about 6–8 hours, plus the owner's time to write and review the PT text.

## ADRs

### ADR-18: One URL with both languages inline, toggled by JavaScript
- **Context:** the owner wants a toggle that switches the language instantly on the same URL; a shared link must keep showing English by default.
- **Options:** (a) two static pages `/` and `/pt/`; (b) both languages in one HTML, toggled by JS; (c) both.
- **Decision:** (b). Each page renders its body twice, EN visible and PT `hidden`; `?lang=pt` opens PT directly.
- **Consequences:** instant switch, one URL, no-JS visitors and crawlers see EN only (PT is not indexed, accepted). HTML size roughly doubles. Ids need a `-pt` suffix in the PT block. First JavaScript on the site.

### ADR-19: The only script is a same-origin `lang.js`, enforced by CSP and the leak scan
- **Context:** the site advertised "no JavaScript"; adding a script widens the attack surface of a public page that is generated from data.
- **Options:** (a) inline script; (b) external same-origin file, CSP meta, scan allowlist; (c) no enforcement.
- **Decision:** (b). Rendered HTML may contain exactly one `<script src="…lang.js" defer></script>` (relative path, ending in `lang.js`) and no `on*=` attributes; anything else blocks the deploy. A CSP meta tag restricts scripts to `'self'`.
- **Consequences:** any future script needs an ADR and a scan change. New eval cases. The about text and the `serve` step are updated.

### ADR-20: Diagrams stay in English
- **Context:** the Archify SVGs are English and technical.
- **Decision:** both languages show the same SVG; only the alt text and the caption are translated.
- **Consequences:** zero extra diagram maintenance; T28 unchanged.

### ADR-21: PT sheet text in the `Publico` tab, EN fallback with warning
- **Context:** sheet-derived names and descriptions need PT text; a new row without a translation must not block the daily publish.
- **Options:** PT columns in the sheet; a YAML in the repo keyed by slug; machine translation.
- **Decision:** columns P (`nome_pt`) and Q (`descricao_pt`) in `Publico`; missing → EN text and a warning in the log and job summary. Repo texts (about, cases, profile) use `.pt.md` files and a `pt:` block in `site.yaml`, with the same fallback.
- **Consequences:** one place per text; the allowlist governs both languages; partially translated pages are possible and visible in the job summary.

## Risks

| Risk | Mitigation |
|---|---|
| A forbidden term in PT text only | Scan covers the whole HTML; eval case with the term only in the PT block (R5). |
| Duplicate ids break accessibility or anchors | `-pt` suffix macro; render test asserts unique ids. |
| The extract range change reads the new columns before they exist | Parse accepts the 15-column header; fields become `None`. |
| CSP meta blocks something the page already uses | Style and images are same-origin or `data:`; render test checks the meta; manual check of the live page after deploy (T13). |
| PT and EN drift (new UI string only in EN) | Key-equality test on `config/strings.yaml`. |
